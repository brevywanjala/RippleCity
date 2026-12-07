"""API handler checks, including Relate's thread-affine connection contract."""

import asyncio

from backend.api import app, create_node, get_node, graph_summary, lifespan, set_node_status, get_investigation, run_what_if, WhatIfRequest, FailureRequest, trial_recovery_plan, RecoveryTrialRequest, analyze_intervention_delay, DelayAnalysisRequest, get_simulation_run, verify_recovery_plan, VerifyPlanRequest, get_recovery_verification
from backend.graph.schema import NodeModel, OperationalStatus, RelationshipModel
from backend.planning.recovery_planner import RecoveryPlan


def test_graph_routes_use_startup_thread_and_serve_assets(tmp_path, monkeypatch):
    monkeypatch.setenv("RELATE_DB_PATH", str(tmp_path / "api-test.relate"))

    async def exercise_handlers():
        async with lifespan(app):
            assert await graph_summary() == {"node_count": 0, "relationship_count": 0}
            node = NodeModel(id="SUB-API-01", name="API Test Substation", type="Substation")
            created = await create_node(node)
            assert created["id"] == "SUB-API-01"
            fetched = await get_node("SUB-API-01")
            assert fetched["name"] == "API Test Substation"
            changed = await set_node_status("SUB-API-01", OperationalStatus.FAILED)
            assert changed["status"] == "FAILED"
            client = app.state.graph
            trace_id = client.record_investigation({
                "query": "test failure", "duration_hours": 2,
                "target_asset": {"id": "SUB-API-01", "name": "API Test Substation"},
                "synthesized_explanation": "grounded", "evidence_chain": ["asset failed"],
                "cascading_consequences": [{"node_id": "WP-API-01"}],
                "critical_facilities_at_risk": [],
                "strategy_comparisons": [{"plan_name": "Test plan", "is_feasible": True,
                    "total_cost_usd": 100, "relative_improvement_pct": 12}],
            })
            assert client.list_investigations()[0]["id"] == trace_id
            detail = await get_investigation(trace_id)
            assert detail["evidence"][0]["statement"] == "asset failed"
            assert detail["simulation"]["cascade_count"] == 1
            assert detail["plans"][0]["recommended"] is True
            assert client.node_count() == 1
            assert len(client.get_all_nodes()) == 1

            water = NodeModel(id="WP-API-01", name="API Water Pump", type="WaterPump")
            client.add_node(water)
            ok, _ = client.add_relationship(RelationshipModel(
                source_id="SUB-API-01", target_id="WP-API-01", type="POWERS"))
            assert ok
            result = await run_what_if(WhatIfRequest(
                initial_failures=[FailureRequest(node_id="SUB-API-01")],
                duration_hours=1,
                relationship_changes=[{"source_id":"SUB-API-01","target_id":"WP-API-01",
                    "type":"POWERS","is_active":False}],
            ))
            assert result["events_count"] > 0
            changed_rel = next(r for r in client.get_all_relationships()
                if r["source_id"] == "SUB-API-01" and r["target_id"] == "WP-API-01")
            assert changed_rel["is_active"] is True
            assert result["graph_changes"]["relationships"][0]["is_active"] is False
            assert result["branch_id"]
            assert result["graph_version"] != result["parent_graph_version"]
            persisted_branch = client.execute_query(
                "MATCH (b:AgentScenarioBranch {id:$id}) RETURN b.graph_version AS graph_version",
                {"id": result["branch_id"]},
            )
            assert persisted_branch[0]["graph_version"] == result["graph_version"]
            branch_run = await get_simulation_run(result["run_record_id"])
            assert branch_run["graph_version"] == result["graph_version"]
            trial = await trial_recovery_plan(RecoveryTrialRequest(
                node_id="SUB-API-01", strategy_type="DO_NOTHING", duration_hours=1))
            assert trial["evaluation"]["strategy_type"] == "DO_NOTHING"
            assert "critical_facility_hours_at_risk" in trial["evaluation"]
            assert "timeline_ticks" in trial["simulation"]
            stored_run = await get_simulation_run(trial["simulation"]["run_record_id"])
            assert stored_run["events"] == trial["simulation"]["events"]
            delay = await analyze_intervention_delay(DelayAnalysisRequest(
                failed_node_id="SUB-API-01", action_node_id="WP-API-01",
                intervention_minutes=[0, 15, 30], duration_hours=1,
            ))
            assert [run["apply_at_minute"] for run in delay["runs"]] == [None, 0, 15, 30]
            assert all("population_minutes_disrupted" in run for run in delay["runs"])
            assert all("critical_facility_outage_minutes" in run for run in delay["runs"])
            assert all("improvement_vs_no_action_pct" in run for run in delay["runs"])

            verified = await verify_recovery_plan(VerifyPlanRequest(
                failed_node_id="SUB-API-01",
                plan=RecoveryPlan(plan_id="api-plan", name="API verifier plan",
                    strategy_type="DO_NOTHING", description="API persistence check", actions=[]),
                duration_hours=1,
            ))
            assert verified["accepted"] is True
            assert verified["verification_id"]
            assert verified["simulation"]["run_record_id"]
            stored_verification = await get_recovery_verification(verified["verification_id"])
            assert stored_verification["accepted"] is True
            assert stored_verification["plan"]["plan_id"] == "api-plan"
            assert stored_verification["run_id"] == verified["simulation"]["run_record_id"]

    asyncio.run(exercise_handlers())
