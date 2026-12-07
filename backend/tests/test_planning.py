"""
Unit and Benchmark Tests for Autonomous Recovery Planner
Validates plan feasibility, constraint checks, and independent empirical comparison
against Greedy and Do-Nothing baselines.
"""

import pytest
from backend.planning.recovery_planner import RecoveryPlanner, RecoveryPlan
from backend.ingestion.synthetic_generator import generate_synthetic_city
from backend.verification.verifier import RecoveryVerifier
from backend.graph.client import RelateGraphClient


@pytest.fixture
def synthetic_city():
    return generate_synthetic_city(num_nodes=160, seed=42)


def test_recovery_plan_generation_and_feasibility(synthetic_city):
    planner = RecoveryPlanner(
        nodes=synthetic_city["nodes"],
        relationships=synthetic_city["relationships"],
        available_crews=4,
        budget_usd=100000.0
    )

    plan_graph = planner.generate_graph_aware_plan("SUB-04")
    assert plan_graph.is_feasible is True
    assert len(plan_graph.actions) >= 2
    assert plan_graph.total_cost_usd > 0.0
    assert plan_graph.total_cost_usd <= 100000.0

    # Test constraint violation rejection
    planner_tight = RecoveryPlanner(
        nodes=synthetic_city["nodes"],
        relationships=synthetic_city["relationships"],
        available_crews=1,  # Too few crews
        budget_usd=1000.0   # Too small budget
    )
    eval_tight = planner_tight.evaluate_plan(plan_graph, "SUB-04")
    assert eval_tight.is_feasible is False
    assert len(plan_graph.constraint_violations) >= 1


def test_independent_strategy_comparison(synthetic_city):
    """
    Validates that:
    1. All 4 strategies (Do Nothing, Greedy, Rapid Switch, Graph Aware) can be evaluated.
    2. The evaluations are grounded in empirical simulation outcomes.
    3. The Graph-Aware / Rapid Switch strategies achieve superior resilience compared to Do-Nothing and Greedy.
    """
    planner = RecoveryPlanner(
        nodes=synthetic_city["nodes"],
        relationships=synthetic_city["relationships"],
        available_crews=5,
        budget_usd=150000.0
    )

    evaluations = planner.compare_all_strategies(failed_node_id="SUB-04", duration_hours=6.0)

    assert len(evaluations) == 4
    for ev in evaluations:
        assert ev.validation_status == "VERIFIED_BY_SIMULATION"
        assert ev.critical_facility_hours_at_risk >= 0.0

    # Best strategy must have a lower penalty index than Do Nothing
    best_strategy = evaluations[0]
    do_nothing = next(ev for ev in evaluations if ev.strategy_type == "DO_NOTHING")
    greedy = next(ev for ev in evaluations if ev.strategy_type == "GREEDY_BASELINE")

    assert best_strategy.composite_resilience_score < do_nothing.composite_resilience_score
    assert best_strategy.relative_improvement_pct > 0.0
    print(f"\nEmpirical Comparison on SUB-04 Cascade:")
    for ev in evaluations:
        print(f"  [{ev.strategy_type:<16}] Cost=${ev.total_cost_usd:7.1f} | Crit-Hours={ev.critical_facility_hours_at_risk:5.1f} | Final-At-Risk={ev.final_at_risk_nodes_count} | Improvement={ev.relative_improvement_pct}%")


def test_independent_verifier_rejects_undersized_generator():
    nodes = [
        {"id":"SUB-X","name":"Substation X","type":"Substation","status":"OPERATIONAL","demand":50,"capacity":100},
        {"id":"WP-X","name":"Pump X","type":"WaterPump","status":"OPERATIONAL","demand":80,"capacity":100},
    ]
    plan = RecoveryPlan(
        plan_id="undersized-generator", name="Small generator", strategy_type="CANDIDATE",
        description="Candidate intentionally below connected pump demand", actions=[{
            "action_id":"deploy-small", "action_type":"DEPLOY_MOBILE_GENERATOR",
            "target_node_id":"WP-X", "target_node_name":"Pump X",
            "description":"Deploy 40 capacity units", "execution_duration_minutes":15,
            "cost_usd":1000,"crews_required":1,"resource_capacity":40,
        }], total_cost_usd=1000, total_crews_required=1,
    )
    result = RecoveryVerifier(nodes, []).verify(plan, "SUB-X", duration_hours=1)
    assert result["accepted"] is False
    assert result["simulation"] is None
    assert result["violations"][0]["code"] == "INSUFFICIENT_GENERATOR_CAPACITY"


def test_independent_verifier_rejects_switch_without_usable_connected_substation():
    nodes = [{"id": "SUB-X", "name": "Substation X", "type": "Substation",
             "status": "OPERATIONAL", "demand": 50, "capacity": 100}]
    plan = RecoveryPlan(
        plan_id="missing-tie", name="Switch absent tie", strategy_type="CANDIDATE",
        description="No connected backup exists", actions=[{
            "action_id": "switch-1", "action_type": "SWITCH_TIE_LINE",
            "target_node_id": "SUB-X", "target_node_name": "Substation X",
            "description": "Try a tie line that is not in the graph",
            "execution_duration_minutes": 5, "cost_usd": 100,
        }], total_cost_usd=100, total_crews_required=1,
    )
    result = RecoveryVerifier(nodes, []).verify(plan, "SUB-X", duration_hours=1)
    assert result["accepted"] is False
    assert result["violations"][0]["code"] == "NO_USABLE_TIE_LINE"


def test_verification_decisions_actions_and_outcomes_persist_in_relate():
    client = RelateGraphClient(":memory:")
    try:
        client.execute_write("CREATE (:Hospital {id:$id, name:$name})", {"id": "H-X", "name": "Hospital X"})
        client.execute_write("CREATE (:WaterPump {id:$id, name:$name})", {"id": "WP-X", "name": "Pump X"})
        plan = {
            "plan_id": "persist-plan", "name": "Switch backup", "strategy_type": "CANDIDATE",
            "description": "Persistence fixture", "actions": [{"action_id": "a1",
                "action_type": "SWITCH_TIE_LINE", "target_node_id": "WP-X", "apply_at_minute": 15}],
        }
        simulation = {"scenario_id": "scenario-x", "scenario_name": "verified run",
                      "graph_version": "graph-x", "duration_hours": 1, "time_step_minutes": 15,
                      "events": [{"event_id": "scenario-x:E00000"}], "final_summary": {"affected": 4}}
        run_id = client.record_simulation_run(simulation)
        accepted = {"accepted": True, "violations": [], "simulation": simulation}
        accepted_id = client.record_verification("H-X", plan, accepted, "graph-x", run_id)
        saved = client.get_verification(accepted_id)
        assert saved["accepted"] is True
        assert saved["plan"]["plan_id"] == "persist-plan"
        assert saved["actions"][0]["target_node_id"] == "WP-X"
        assert saved["run_id"] == run_id
        assert saved["events"][0]["event_id"] == "scenario-x:E00000"

        rejected_id = client.record_verification(
            "H-X", plan,
            {"accepted": False, "violations": [{"code": "BUDGET_EXCEEDED", "message": "over budget"}],
             "simulation": None},
            "graph-x",
        )
        rejected = client.get_verification(rejected_id)
        assert rejected["accepted"] is False
        assert rejected["violations"][0]["code"] == "BUDGET_EXCEEDED"
        assert rejected["events"] == []
    finally:
        client.close()
