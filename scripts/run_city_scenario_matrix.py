"""Run the documented synthetic city outage/graph-change acceptance matrix."""

import json
from pathlib import Path

from backend.simulation.engine import SimulationEngine, SimulationScenario

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "datasets/scenarios/city_resilience_matrix.json"
DATA = ROOT / "datasets/synthetic/rippleford_160.json"
JSON_OUT = ROOT / "datasets/benchmarks/city-scenario-results.json"
REPORT = ROOT / "docs/city-scenario-report.md"


def metrics(result):
    ticks = result["timeline_ticks"]
    step = result["time_step_minutes"]
    hospital_risk_time = next((e["time_minutes"] for e in result["events"]
                               if e["node_id"] == "H-02" and e["new_status"] in {"AT_RISK", "FAILED"}), None)
    critical_outage_minutes = sum(
        step for tick in ticks[:-1]
        for state in tick["node_states"].values()
        if state["type"] in {"Hospital", "EmergencyFacility"}
        and state["status"] in {"FAILED", "AT_RISK", "DEGRADED"}
    )
    return {
        "events": result["events_count"],
        "graph_version": result["graph_version"],
        "population_minutes_disrupted": sum(
            tick["summary"]["total_population_affected"] * step for tick in ticks[:-1]
        ),
        "final_affected_population_units": result["final_summary"]["total_population_affected"],
        "critical_facility_outage_minutes": critical_outage_minutes,
        "hospital_at_risk_at_minute": hospital_risk_time,
        "final_failed_nodes": result["final_summary"]["status_counts"].get("FAILED", 0),
    }


def main():
    city = json.loads(DATA.read_text(encoding="utf-8"))
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    base_nodes, base_rels = city["nodes"], city["relationships"]
    results = []
    for case in matrix["cases"]:
        nodes, rels = json.loads(json.dumps(base_nodes)), json.loads(json.dumps(base_rels))
        intervention = []
        change = "No graph changes"
        if case["kind"] == "relationship":
            edge = next(r for r in rels if r["source_id"] == case["source_id"]
                        and r["target_id"] == case["target_id"]
                        and r["type"] == case["relationship_type"])
            edge["is_active"] = case["is_active"]
            change = f"{case['source_id']} -[{case['relationship_type']}]-> {case['target_id']}: is_active={case['is_active']}"
        elif case["kind"] == "node_property":
            node = next(n for n in nodes if n["id"] == case["node_id"])
            before = node[case["property"]]
            node[case["property"]] = case["value"]
            change = f"{case['node_id']}.{case['property']}: {before} -> {case['value']} minutes"
        elif case["kind"] == "intervention":
            intervention = [{"node_id": case["node_id"], "action": case["action"],
                             "apply_at_minute": case["apply_at_minute"],
                             "params": {"refuel_minutes": case["refuel_minutes"]}}]
            change = f"{case['action']} at +{case['apply_at_minute']} minutes on {case['node_id']}"
            if case["action"] == "SWITCH_TIE_LINE":
                intervention[0]["params"] = {"description": "Operator switches the standby substation tie-line"}
        result = SimulationEngine(nodes, rels).run(SimulationScenario(
            name=case["id"], duration_hours=matrix["default_horizon_hours"],
            time_step_minutes=matrix["timestep_minutes"],
            initial_failures=[{"node_id": case["failed_node_id"], "fail_at_minute": 0}],
            interventions=intervention,
        ))
        results.append({"case_id": case["id"], "change": change, **metrics(result)})

    baseline = results[0]
    for row in results:
        row["population_minutes_change_vs_baseline"] = row["population_minutes_disrupted"] - baseline["population_minutes_disrupted"]
        row["population_minutes_change_pct_vs_baseline"] = round(
            (row["population_minutes_disrupted"] - baseline["population_minutes_disrupted"])
            / baseline["population_minutes_disrupted"] * 100, 1
        ) if baseline["population_minutes_disrupted"] else 0.0
    payload = {"source_graph": DATA.relative_to(ROOT).as_posix(), "node_count": len(base_nodes),
               "relationship_count": len(base_rels), "seed": city.get("seed", matrix["seed"]),
               "duration_hours": matrix["default_horizon_hours"],
               "timestep_minutes": matrix["timestep_minutes"], "results": results}
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        "# RippleCity city scenario report", "",
        f"Generated from `{payload['source_graph']}`: {len(base_nodes)} nodes, {len(base_rels)} relationships, seed {payload['seed']}.",
        f"Each case runs a {payload['duration_hours']}-hour outage simulation at {payload['timestep_minutes']}-minute resolution.",
        "All figures are synthetic model outputs. Population units can overlap across assets because residents are not individually identified.", "",
        "| Scenario | Connection/property/action changed | Events | Population-minutes | Change vs baseline | Final affected units | H-02 at-risk time | Critical facility outage min |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in results:
        risk = "None" if row["hospital_at_risk_at_minute"] is None else f"+{row['hospital_at_risk_at_minute']} min"
        lines.append(f"| `{row['case_id']}` | {row['change']} | {row['events']} | {row['population_minutes_disrupted']:,.0f} | {row['population_minutes_change_pct_vs_baseline']:+.1f}% | {row['final_affected_population_units']:,} | {risk} | {row['critical_facility_outage_minutes']:,} |")
    lines += ["", "## Reading the results", "",
              "The water-service edge test checks service loss when the hospital loses its final water supplier. The primary power edge case is a redundancy test: remaining supplier paths keep the modeled impact unchanged. The explicit substation tie switch is capacity-aware and only takes effect when requested. The water-pump `CONNECTED_TO` control remains unchanged because pump-to-pump transfers are not currently modeled.",
              "Early and late backup refueling compare the same initial outage with a deterministic action schedule. A late action does not remove a threshold event already recorded.", "",
              f"Machine-readable output: `{JSON_OUT.relative_to(ROOT).as_posix()}`.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT)
    for row in results:
        print(f"{row['case_id']}: events={row['events']}, pop_min={row['population_minutes_disrupted']}, change={row['population_minutes_change_pct_vs_baseline']:+.1f}%, H02-risk={row['hospital_at_risk_at_minute']}")


if __name__ == "__main__":
    main()
