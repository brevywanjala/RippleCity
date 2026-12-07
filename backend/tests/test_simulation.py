"""
Unit and Deterministic Validation Tests for Simulation Engine
Tests the Six-Hour Substation Cascade, cycle stability, backup exhaustion,
threshold transitions, and deterministic replay.
"""

import json
import pytest

from backend.simulation.engine import SimulationEngine, SimulationScenario
from backend.ingestion.synthetic_generator import generate_synthetic_city
from backend.graph.schema import OperationalStatus, InfrastructureType


@pytest.fixture
def synthetic_city():
    return generate_synthetic_city(num_nodes=160, seed=42)


def test_six_hour_substation_cascade(synthetic_city):
    """
    Validates the central demonstration cascade:
    1. SUB-04 fails at t=0m.
    2. WP-03 loses grid power, operates on backup generator for 30m.
    3. At t=30m, WP-03 exhausts backup and fails.
    4. H-02 loses water feed, consumes 60m buffer reserve.
    5. At t=90m, H-02 buffer is exhausted and H-02 transitions to AT_RISK.
    """
    engine = SimulationEngine(
        nodes=synthetic_city["nodes"],
        relationships=synthetic_city["relationships"]
    )

    scenario = SimulationScenario(
        name="Six-Hour Substation Failure",
        duration_hours=6.0,
        time_step_minutes=15.0,
        initial_failures=[
            {"node_id": "SUB-04", "fail_at_minute": 0.0, "duration_minutes": 360.0}
        ]
    )

    result = engine.run(scenario)

    assert result["scenario_name"] == "Six-Hour Substation Failure"
    assert len(result["timeline_ticks"]) == 25  # 0 to 360 at 15m steps = 25 ticks

    # Check SUB-04 failed at t=0
    tick_0 = result["timeline_ticks"][0]
    sub04_state_0 = tick_0["node_states"]["SUB-04"]
    assert sub04_state_0["status"] == OperationalStatus.FAILED.value

    # Check WP-03 at t=0 is DEGRADED (on backup generator)
    wp03_state_0 = tick_0["node_states"]["WP-03"]
    assert wp03_state_0["backup_active"] is True
    assert wp03_state_0["status"] == OperationalStatus.DEGRADED.value

    # Check WP-03 at t=30 is FAILED (backup duration was 30m)
    # tick 2 = 30 min
    tick_30 = result["timeline_ticks"][2]
    wp03_state_30 = tick_30["node_states"]["WP-03"]
    assert wp03_state_30["status"] == OperationalStatus.FAILED.value
    assert wp03_state_30["backup_minutes_left"] == 0.0

    # Check H-02:
    # At t=30, H-02 lost water feed, but has water buffer (60m)
    h02_state_30 = tick_30["node_states"]["H-02"]
    assert h02_state_30["status"] == OperationalStatus.DEGRADED.value

    # At t=90 (tick 6), H-02 water buffer reaches 0, transitions to AT_RISK!
    tick_90 = result["timeline_ticks"][6]
    h02_state_90 = tick_90["node_states"]["H-02"]
    assert h02_state_90["status"] == OperationalStatus.AT_RISK.value

    # Final tick summary
    final_tick = result["timeline_ticks"][-1]
    assert final_tick["summary"]["status_counts"][OperationalStatus.FAILED.value] >= 3
    assert final_tick["summary"]["status_counts"][OperationalStatus.AT_RISK.value] >= 1


def test_deterministic_replay_consistency(synthetic_city):
    """
    Validates 100% reproducibility: running the same simulation multiple times
    must produce bit-for-bit identical events and tick summaries.
    """
    engine = SimulationEngine(
        nodes=synthetic_city["nodes"],
        relationships=synthetic_city["relationships"]
    )

    scenario = SimulationScenario(
        name="Reproducibility Test",
        duration_hours=4.0,
        time_step_minutes=15.0,
        initial_failures=[{"node_id": "SUB-04", "fail_at_minute": 0.0}]
    )

    run_1 = engine.run(scenario)
    run_2 = engine.run(scenario)

    assert run_1["events_count"] == run_2["events_count"]
    assert run_1["final_summary"] == run_2["final_summary"]
    assert json.dumps(run_1["timeline_ticks"]) == json.dumps(run_2["timeline_ticks"])


def test_cycle_stability():
    """
    Validates that circular network dependencies do not cause infinite loops.
    """
    circular_nodes = [
        {"id": "A", "type": "Substation", "status": "OPERATIONAL", "capacity": 100.0, "demand": 50.0},
        {"id": "B", "type": "Substation", "status": "OPERATIONAL", "capacity": 100.0, "demand": 50.0},
        {"id": "C", "type": "Substation", "status": "OPERATIONAL", "capacity": 100.0, "demand": 50.0}
    ]
    circular_rels = [
        {"source_id": "A", "target_id": "B", "type": "POWERS", "is_active": True},
        {"source_id": "B", "target_id": "C", "type": "POWERS", "is_active": True},
        {"source_id": "C", "target_id": "A", "type": "POWERS", "is_active": True}
    ]

    engine = SimulationEngine(nodes=circular_nodes, relationships=circular_rels)
    scenario = SimulationScenario(
        name="Cycle Test",
        duration_hours=1.0,
        time_step_minutes=15.0,
        initial_failures=[{"node_id": "A", "fail_at_minute": 0.0}]
    )

    result = engine.run(scenario)
    assert len(result["timeline_ticks"]) == 5
    assert result["timeline_ticks"][-1]["node_states"]["A"]["status"] == "FAILED"


def test_early_and_late_backup_fuel_intervention_preserve_threshold_history(synthetic_city):
    engine = SimulationEngine(synthetic_city["nodes"], synthetic_city["relationships"])

    def run_at(minute):
        return engine.run(SimulationScenario(
            name=f"Fuel response at {minute}", duration_hours=3, time_step_minutes=15,
            initial_failures=[{"node_id": "SUB-04", "fail_at_minute": 0}],
            interventions=[{"node_id": "WP-03", "action": "ACTIVATE_BACKUP_FUEL",
                            "apply_at_minute": minute, "params": {"refuel_minutes": 180}}],
        ))

    early = run_at(0)
    late = run_at(105)
    early_hospital_risk = [event for event in early["events"]
                           if event["node_id"] == "H-02" and event["new_status"] == "AT_RISK"]
    late_hospital_risk = [event for event in late["events"]
                          if event["node_id"] == "H-02" and event["new_status"] == "AT_RISK"]
    assert not early_hospital_risk
    assert late_hospital_risk and late_hospital_risk[0]["time_minutes"] == 75
    assert late["events"][-1]["event_id"].startswith(late["scenario_id"])
    assert late["events"][-1]["graph_version"] == late["graph_version"]
    assert late["events"][-1]["rule_id"]
    assert late["events"][-1]["output_state_change"]["to"] == late["events"][-1]["new_status"]


def test_event_ids_and_graph_version_are_deterministic(synthetic_city):
    engine = SimulationEngine(synthetic_city["nodes"], synthetic_city["relationships"])
    scenario = SimulationScenario(name="event metadata replay", duration_hours=1,
                                  initial_failures=[{"node_id": "SUB-04"}])
    first = engine.run(scenario)
    second = engine.run(scenario)
    assert first["graph_version"] == second["graph_version"]
    assert [event["event_id"] for event in first["events"]] == [event["event_id"] for event in second["events"]]
    assert [event["triggering_event_ids"] for event in first["events"]] == [event["triggering_event_ids"] for event in second["events"]]


def test_standby_tie_line_requires_explicit_switch_and_restores_target(synthetic_city):
    engine = SimulationEngine(synthetic_city["nodes"], synthetic_city["relationships"])
    baseline = engine.run(SimulationScenario(
        name="tie line remains standby", duration_hours=1,
        initial_failures=[{"node_id": "SUB-04"}],
    ))
    switched = engine.run(SimulationScenario(
        name="operator switches standby tie", duration_hours=1,
        initial_failures=[{"node_id": "SUB-04"}],
        interventions=[{"node_id": "SUB-04", "action": "SWITCH_TIE_LINE",
                        "apply_at_minute": 15, "params": {}}],
    ))
    baseline_state = baseline["timeline_ticks"][-1]["node_states"]["SUB-04"]
    switched_state = switched["timeline_ticks"][-1]["node_states"]["SUB-04"]
    assert baseline_state["status"] == "FAILED"
    assert switched_state["status"] == "OPERATIONAL"
    sub04 = next(node for node in synthetic_city["nodes"] if node["id"] == "SUB-04")
    assert switched_state["power_in_ratio"] == round(min(1.0, 150 / sub04["demand"]), 2)
    action_event = next(event for event in switched["events"] if "tie-line" in event["reason"])
    assert "SUB-07" in action_event["evidence_chain"][0]
    assert action_event["time_minutes"] == 15


def test_tie_line_without_operational_neighbor_does_not_restore_target(synthetic_city):
    relationships = [dict(rel) for rel in synthetic_city["relationships"]]
    for rel in relationships:
        if rel["type"] == "CONNECTED_TO" and rel["source_id"] == "SUB-07" and rel["target_id"] == "SUB-04":
            rel["is_active"] = False
    result = SimulationEngine(synthetic_city["nodes"], relationships).run(SimulationScenario(
        name="unavailable tie line", duration_hours=1,
        initial_failures=[{"node_id": "SUB-04"}],
        interventions=[{"node_id": "SUB-04", "action": "SWITCH_TIE_LINE",
                        "apply_at_minute": 15, "params": {}}],
    ))
    assert result["timeline_ticks"][-1]["node_states"]["SUB-04"]["status"] == "FAILED"
    rejection = next(event for event in result["events"] if "switch rejected" in event["reason"])
    assert rejection["new_status"] == "FAILED"
