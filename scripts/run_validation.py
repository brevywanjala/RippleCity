"""Reproducible scale and connected-context ablations for RippleCity.

Run: python -m scripts.run_validation
The compact JSON report is written to datasets/benchmarks/latest.json.
"""

import json
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from backend.graph.schema import InfrastructureType, OperationalStatus, RelationshipType
from backend.ingestion.synthetic_generator import generate_synthetic_city
from backend.planning.recovery_planner import RecoveryPlanner
from backend.simulation.engine import SimulationEngine, SimulationScenario


ROOT = Path(__file__).resolve().parents[1]


def expand_nodes(city: dict, target_count: int) -> list[dict]:
    nodes = list(city["nodes"])
    for index in range(len(nodes), target_count):
        nodes.append({
            "id": f"SCALE-{index:05d}",
            "name": f"Synthetic scale asset {index:05d}",
            "type": InfrastructureType.ROAD.value,
            "status": OperationalStatus.OPERATIONAL.value,
            "capacity": 1.0,
            "demand": 0.0,
            "criticality": 0.0,
            "has_backup": False,
            "backup_duration_minutes": 0.0,
            "population_served": 0,
        })
    return nodes


def simulate(nodes: list[dict], relationships: list[dict], duration_hours: float = 3.0) -> dict:
    scenario = SimulationScenario(
        name="SUB-04 outage validation",
        duration_hours=duration_hours,
        time_step_minutes=15.0,
        initial_failures=[{"node_id": "SUB-04", "fail_at_minute": 0.0}],
    )
    return SimulationEngine(nodes, relationships).run(scenario)


def run_scale() -> list[dict]:
    city = generate_synthetic_city(num_nodes=160, seed=42)
    results = []
    for target in (150, 1000, 5000, 10000):
        nodes = city["nodes"][:target] if target < len(city["nodes"]) else expand_nodes(city, target)
        # Ensure the pivotal scenario component is retained at all requested sizes.
        if not any(n["id"] == "SUB-04" for n in nodes):
            nodes = list(city["nodes"])
        ids = {n["id"] for n in nodes}
        rels = [r for r in city["relationships"] if r["source_id"] in ids and r["target_id"] in ids]
        durations = []
        output = None
        for _ in range(3):
            start = time.perf_counter()
            output = simulate(nodes, rels, duration_hours=1.0)
            durations.append((time.perf_counter() - start) * 1000)
        results.append({
            "requested_nodes": target,
            "actual_nodes": len(nodes),
            "relationships": len(rels),
            "ticks": len(output["timeline_ticks"]),
            "median_runtime_ms": round(statistics.median(durations), 2),
            "events": output["events_count"],
        })
    return results


def run_ablations() -> dict:
    city = generate_synthetic_city(num_nodes=160, seed=42)
    nodes, rels = city["nodes"], city["relationships"]
    connected = simulate(nodes, rels)
    flat = simulate(nodes, [])

    pivotal = [
        r for r in rels
        if r["source_id"] == "SUB-04"
        and r["target_id"] == "WP-03"
        and r["type"] == RelationshipType.POWERS.value
    ]
    mutated_rels = [r for r in rels if r not in pivotal]
    mutated = simulate(nodes, mutated_rels)

    planner = RecoveryPlanner(nodes=nodes, relationships=rels)
    plans = planner.compare_all_strategies("SUB-04", duration_hours=3.0)

    def outcome(result: dict) -> dict:
        final = result["final_summary"]
        return {
            "events": result["events_count"],
            "failed_nodes": final["status_counts"].get("FAILED", 0),
            "at_risk_nodes": final["status_counts"].get("AT_RISK", 0),
            "population_affected": final["total_population_affected"],
            "critical_facilities_at_risk": [
                f["id"] for f in final["critical_facilities_at_risk"]
            ],
        }

    return {
        "graph_vs_flat_no_relationships": {
            "graph": outcome(connected),
            "flat_control": outcome(flat),
        },
        "pivotal_edge_mutation": {
            "removed_edge_count": len(pivotal),
            "graph": outcome(connected),
            "edge_removed": outcome(mutated),
        },
        "planner_comparison": [p.model_dump() for p in plans],
    }


def main() -> None:
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": 42,
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "scale_benchmark": run_scale(),
        "ablations": run_ablations(),
        "limitations": [
            "Scale filler assets are isolated synthetic nodes; the benchmark measures engine state/timeline overhead, not realistic 10k-node topology density.",
            "Flat control removes all relationship data; it demonstrates the impact of graph context for this scenario, not a general-purpose flat-model benchmark.",
            "One fixed seed and one scenario are used; results are descriptive, not statistical evidence across cities.",
        ],
    }
    output = ROOT / "datasets" / "benchmarks" / "latest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote validation report: {output}")
    print(json.dumps(report["scale_benchmark"], indent=2))


if __name__ == "__main__":
    main()
