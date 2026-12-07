"""Acceptance matrix for representative normal-city outages and graph changes."""

import copy

from backend.ingestion.synthetic_generator import generate_synthetic_city
from backend.simulation.engine import SimulationEngine, SimulationScenario


def run(nodes, relationships, *, failures=None, interventions=None, hours=6):
    return SimulationEngine(nodes, relationships).run(SimulationScenario(
        name="City scenario acceptance",
        duration_hours=hours,
        time_step_minutes=15,
        initial_failures=failures or [{"node_id": "SUB-04", "fail_at_minute": 0}],
        interventions=interventions or [],
    ))


def affected_population_minutes(result):
    ticks = result["timeline_ticks"]
    return sum(tick["summary"]["total_population_affected"] * 15 for tick in ticks[:-1])


def hospital_risk_minutes(result):
    return sum(
        15 for tick in result["timeline_ticks"][:-1]
        if tick["node_states"]["H-02"]["status"] in {"AT_RISK", "FAILED"}
    )


def test_seeded_city_starts_operational_and_primary_outage_cascades():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    normal_day = SimulationEngine(city["nodes"], city["relationships"]).run(
        SimulationScenario(name="Normal operations", duration_hours=1, time_step_minutes=15)
    )
    assert all(state["status"] == "OPERATIONAL"
               for tick in normal_day["timeline_ticks"] for state in tick["node_states"].values())
    baseline = run(city["nodes"], city["relationships"])
    assert all(node["status"] == "OPERATIONAL" for node in city["nodes"])
    transitions = {(event["node_id"], event["new_status"]) for event in baseline["events"]}
    assert ("SUB-04", "FAILED") in transitions
    assert any(node_id == "WP-03" for node_id, _ in transitions)
    assert any(node_id == "H-02" and status == "AT_RISK" for node_id, status in transitions)


def test_every_seeded_infrastructure_asset_can_be_failed_without_invalid_state():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    infrastructure = [node for node in city["nodes"] if node["type"] != "RoadSegment"]
    for node in infrastructure:
        result = run(city["nodes"], city["relationships"], failures=[{"node_id": node["id"], "fail_at_minute": 0}], hours=1)
        assert len(result["timeline_ticks"]) == 5
        assert result["timeline_ticks"][0]["node_states"][node["id"]]["status"] == "FAILED"
        assert all(state["status"] in {"OPERATIONAL", "DEGRADED", "AT_RISK", "FAILED", "RECOVERING"}
                   for tick in result["timeline_ticks"] for state in tick["node_states"].values())
        assert result["graph_version"] and result["scenario_id"]


def test_remove_primary_power_edge_is_absorbed_by_remaining_power_suppliers():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    base = run(city["nodes"], city["relationships"])
    changed = copy.deepcopy(city["relationships"])
    edge = next(r for r in changed if r["source_id"] == "SUB-04" and r["target_id"] == "WP-03" and r["type"] == "POWERS")
    edge["is_active"] = False
    ablated = run(city["nodes"], changed)
    assert any(e["node_id"] == "H-02" and e["new_status"] == "AT_RISK" for e in base["events"])
    assert ablated["graph_version"] != base["graph_version"]
    assert affected_population_minutes(ablated) == affected_population_minutes(base)


def test_removing_hospital_water_edge_causes_earlier_risk_and_more_disruption():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    base = run(city["nodes"], city["relationships"])
    changed = copy.deepcopy(city["relationships"])
    edge = next(r for r in changed if r["source_id"] == "WP-03" and r["target_id"] == "H-02" and r["type"] == "SUPPLIES_WATER_TO")
    edge["is_active"] = False
    ablated = run(city["nodes"], changed)
    base_risk = next(e["time_minutes"] for e in base["events"] if e["node_id"] == "H-02" and e["new_status"] == "AT_RISK")
    changed_risk = next(e["time_minutes"] for e in ablated["events"] if e["node_id"] == "H-02" and e["new_status"] == "AT_RISK")
    assert changed_risk < base_risk
    assert affected_population_minutes(ablated) > affected_population_minutes(base)
    assert ablated["graph_version"] != base["graph_version"]


def test_remove_noncausal_connection_changes_graph_but_not_simulation_outcome():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    base = run(city["nodes"], city["relationships"])
    changed = copy.deepcopy(city["relationships"])
    edge = next(r for r in changed if r["source_id"] == "WP-06" and r["target_id"] == "WP-03" and r["type"] == "CONNECTED_TO")
    edge["is_active"] = False
    result = run(city["nodes"], changed)
    assert result["graph_version"] != base["graph_version"]
    event_projection = lambda run_result: [
        (e["time_minutes"], e["node_id"], e["previous_status"], e["new_status"], e["reason"])
        for e in run_result["events"]
    ]
    assert event_projection(result) == event_projection(base)
    assert affected_population_minutes(result) == affected_population_minutes(base)


def test_more_backup_capacity_delays_hospital_threshold_and_reduces_risk():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    base = run(city["nodes"], city["relationships"])
    nodes = copy.deepcopy(city["nodes"])
    pump = next(node for node in nodes if node["id"] == "WP-03")
    pump["backup_duration_minutes"] = 120
    extended = run(nodes, city["relationships"])
    risk = lambda result: next(e["time_minutes"] for e in result["events"] if e["node_id"] == "H-02" and e["new_status"] == "AT_RISK")
    assert risk(extended) > risk(base)
    assert hospital_risk_minutes(extended) < hospital_risk_minutes(base)


def test_early_refuel_delays_threshold_and_late_refuel_preserves_recorded_harm():
    city = generate_synthetic_city(num_nodes=160, seed=42)
    early = run(city["nodes"], city["relationships"], interventions=[{
        "node_id": "WP-03", "action": "ACTIVATE_BACKUP_FUEL", "apply_at_minute": 0,
        "params": {"refuel_minutes": 180},
    }])
    late = run(city["nodes"], city["relationships"], interventions=[{
        "node_id": "WP-03", "action": "ACTIVATE_BACKUP_FUEL", "apply_at_minute": 105,
        "params": {"refuel_minutes": 180},
    }])
    early_risk = next(e for e in early["events"] if e["node_id"] == "H-02" and e["new_status"] == "AT_RISK")
    assert early_risk["time_minutes"] == 255
    late_risk = next(e for e in late["events"] if e["node_id"] == "H-02" and e["new_status"] == "AT_RISK")
    assert late_risk["time_minutes"] == 75
