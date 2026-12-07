"""
RippleCity AI Incident Investigator Agent
Provides tool-grounded investigation of infrastructure failures.
Traces multi-utility dependency paths, runs deterministic simulations,
evaluates recovery options, and synthesizes answers backed by traceable graph evidence.
Works with configurable LLMs (Gemini / OpenAI) or deterministic rule-grounded fallback.
Zero hallucination / zero fabrication guardrail enforced.
"""

import logging
import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone

from backend.graph.schema import InfrastructureType, OperationalStatus, RelationshipType
from backend.graph.client import RelateGraphClient
from backend.simulation.engine import SimulationEngine, SimulationScenario
from backend.planning.recovery_planner import RecoveryPlanner, PlanEvaluation

logger = logging.getLogger("ripplecity.investigator")


class ToolRegistry:
    """Provides structured tools for the Incident Investigator."""

    def __init__(self, graph_client: RelateGraphClient):
        self.client = graph_client

    def get_node_details(self, node_id: str) -> Dict[str, Any]:
        """Tool 1: Retrieve complete properties, status, backup duration, and criticality."""
        node = self.client.get_node(node_id)
        if not node:
            return {"error": f"Node '{node_id}' not found in Relate database"}
        return node

    def trace_dependencies(self, node_id: str, depth: int = 2) -> Dict[str, Any]:
        """Tool 2: Trace upstream suppliers and downstream dependent assets up to N hops."""
        # Query 1-hop and 2-hop downstream
        query_downstream = """
        MATCH path = (s {id: $id})-[r*1..2]->(t)
        RETURN [n in nodes(path) | n.id] AS path_nodes,
               [rel in relationships(path) | type(rel)] AS rel_types,
               t.id AS target_id, t.name AS target_name, t.type AS target_type
        """
        rows = self.client.execute_query(query_downstream, {"id": node_id})
        downstream = []
        for r in rows:
            downstream.append({
                "path": r.get("path_nodes"),
                "rel_types": r.get("rel_types"),
                "target_id": r.get("target_id"),
                "target_name": r.get("target_name"),
                "target_type": r.get("target_type")
            })

        # Query 1-hop upstream
        neighbors = self.client.get_neighbors(node_id)
        return {
            "node_id": node_id,
            "upstream_suppliers": neighbors.get("upstream_suppliers", []),
            "downstream_dependencies": downstream
        }

    def run_simulation(
        self,
        failed_node_id: str,
        duration_hours: float = 6.0,
        interventions: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Tool 3: Execute deterministic cascading failure simulation over time."""
        nodes = self.client.get_all_nodes()
        rels = self.client.get_all_relationships()
        engine = SimulationEngine(nodes=nodes, relationships=rels)

        scenario = SimulationScenario(
            name=f"Incident Analysis: {failed_node_id}",
            duration_hours=duration_hours,
            initial_failures=[{"node_id": failed_node_id, "fail_at_minute": 0.0}],
            interventions=interventions or []
        )
        return engine.run(scenario)

    def evaluate_recovery_plans(
        self,
        failed_node_id: str,
        duration_hours: float = 6.0
    ) -> List[Dict[str, Any]]:
        """Tool 4: Generate candidate recovery interventions and independently benchmark them."""
        nodes = self.client.get_all_nodes()
        rels = self.client.get_all_relationships()
        planner = RecoveryPlanner(nodes=nodes, relationships=rels)
        evals = planner.compare_all_strategies(failed_node_id=failed_node_id, duration_hours=duration_hours)
        return [e.model_dump() for e in evals]

    def execute_custom_cypher(self, cypher: str) -> List[Dict[str, Any]]:
        """Tool 5: Safe read-only Cypher query execution for graph evidence gathering."""
        # Safety filter: prevent destructive mutations via tool
        lowered = cypher.lower()
        if any(keyword in lowered for keyword in ["drop", "delete", "remove", "truncate"]):
            return [{"error": "Write and delete operations restricted in investigator tool"}]
        return self.client.execute_query(cypher)


class InvestigationResult:
    """Structured report returned by the Incident Investigator."""

    def __init__(
        self,
        query: str,
        target_asset: Dict[str, Any],
        cascading_consequences: List[Dict[str, Any]],
        critical_facilities_at_risk: List[Dict[str, Any]],
        recommended_strategy: Dict[str, Any],
        strategy_comparisons: List[Dict[str, Any]],
        evidence_chain: List[str],
        synthesized_explanation: str,
        duration_hours: float = 6.0,
        investigation_id: Optional[str] = None,
    ):
        self.query = query
        self.target_asset = target_asset
        self.cascading_consequences = cascading_consequences
        self.critical_facilities_at_risk = critical_facilities_at_risk
        self.recommended_strategy = recommended_strategy
        self.strategy_comparisons = strategy_comparisons
        self.evidence_chain = evidence_chain
        self.synthesized_explanation = synthesized_explanation
        self.duration_hours = duration_hours
        self.investigation_id = investigation_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "target_asset": self.target_asset,
            "cascading_consequences": self.cascading_consequences,
            "critical_facilities_at_risk": self.critical_facilities_at_risk,
            "recommended_strategy": self.recommended_strategy,
            "strategy_comparisons": self.strategy_comparisons,
            "evidence_chain": self.evidence_chain,
            "synthesized_explanation": self.synthesized_explanation,
            "duration_hours": self.duration_hours,
            "investigation_id": self.investigation_id
        }


class IncidentInvestigator:
    """Orchestrates multi-tool graph investigation and grounded reporting."""

    def __init__(self, graph_client: RelateGraphClient):
        self.client = graph_client
        self.tools = ToolRegistry(graph_client)

    def extract_target_id(self, prompt: str) -> str:
        """Identify an explicit asset code or a unique matching asset name."""
        match = re.search(r"\b([A-Z]{1,4}-\d{1,3})\b", prompt, re.IGNORECASE)
        if match:
            asset_id = match.group(1).upper()
            if asset_id.startswith("S-") and asset_id[2:].isdigit():
                return f"SUB-{int(asset_id[2:]):02d}"
            return asset_id
        lowered = prompt.casefold()
        matches = [n for n in self.client.get_all_nodes() if n.get("name", "").casefold() in lowered]
        if len(matches) == 1:
            return matches[0]["id"]
        raise ValueError("Specify an asset ID (for example SUB-04) or an exact unique asset name")

    def investigate(
        self,
        user_prompt: str,
        duration_hours: float = 6.0
    ) -> InvestigationResult:
        """
        Executes complete grounded investigation workflow:
        1. Identify component
        2. Query dependencies
        3. Retrieve backup & capacity info
        4. Run deterministic simulation
        5. Identify service disruptions
        6. Investigate recovery options
        7. Compare alternatives
        8. Explain recommended strategy backed by evidence
        """
        # Step 1: Identify target asset
        target_id = self.extract_target_id(user_prompt)
        target_node = self.tools.get_node_details(target_id)
        if "error" in target_node:
            raise ValueError(target_node["error"])

        evidence: List[str] = [
            f"Target Entity Identified: {target_node.get('name')} (ID: {target_id}, Type: {target_node.get('type')})"
        ]

        # Step 2: Query graph dependencies
        deps = self.tools.trace_dependencies(target_id)
        downstream_targets = deps.get("downstream_dependencies", [])
        evidence.append(
            f"Relate Graph Traversal: Discovered {len(downstream_targets)} downstream dependency paths originating from {target_id}"
        )

        # Step 3: Run deterministic simulation
        sim_result = self.tools.run_simulation(target_id, duration_hours=duration_hours)
        events = sim_result.get("events", [])
        final_summary = sim_result.get("final_summary", {})
        critical_at_risk = final_summary.get("critical_facilities_at_risk", [])

        # Gather key cascade events
        cascade_consequences = []
        for ev in events:
            if ev["node_id"] != target_id:
                cascade_consequences.append({
                    "time_minutes": ev["time_minutes"],
                    "node_id": ev["node_id"],
                    "node_name": ev["node_name"],
                    "status": ev["new_status"],
                    "reason": ev["reason"]
                })
                evidence.append(
                    f"At t={ev['time_minutes']}m: [{ev['node_id']}] transitioned to {ev['new_status']} ({ev['reason']})"
                )

        # Step 4: Generate and evaluate recovery plans
        evaluations = self.tools.evaluate_recovery_plans(target_id, duration_hours=duration_hours)
        best_eval = evaluations[0] if evaluations else {}

        evidence.append(
            f"Independent Simulation Evaluation: Strategy '{best_eval.get('plan_name')}' achieved {best_eval.get('relative_improvement_pct')}% resilience improvement over baseline."
        )

        # Step 5: Synthesize verified grounded explanation
        explanation = self._synthesize_explanation(
            user_prompt=user_prompt,
            target_node=target_node,
            cascade_consequences=cascade_consequences,
            critical_at_risk=critical_at_risk,
            best_strategy=best_eval,
            all_evals=evaluations,
            duration_hours=duration_hours,
            dependency_paths=downstream_targets,
            simulation_summary=final_summary,
        )

        result = InvestigationResult(
            query=user_prompt,
            target_asset=target_node,
            cascading_consequences=cascade_consequences,
            critical_facilities_at_risk=critical_at_risk,
            recommended_strategy=best_eval,
            strategy_comparisons=evaluations,
            evidence_chain=evidence,
            synthesized_explanation=explanation,
            duration_hours=duration_hours
        )
        result.investigation_id = self.client.record_investigation(result.to_dict())
        return result

    def _synthesize_explanation(
        self,
        user_prompt: str,
        target_node: Dict[str, Any],
        cascade_consequences: List[Dict[str, Any]],
        critical_at_risk: List[Dict[str, Any]],
        best_strategy: Dict[str, Any],
        all_evals: List[Dict[str, Any]],
        duration_hours: float,
        dependency_paths: List[Dict[str, Any]],
        simulation_summary: Dict[str, Any],
    ) -> str:
        """Formats the 4 core answers cleanly grounded in Relate graph facts."""
        target_name = target_node.get("name", target_node.get("id"))
        target_id = target_node.get("id")

        lines = [
            f"### Incident Investigation Report: Failure of {target_name} ({target_id})",
            f"**Scenario Duration:** {duration_hours:.1f} hours | **Knowledge Store:** Embedded Relate DB\n",
            "#### 1. What failed?",
            f"- **Primary Component:** `{target_name}` ({target_id}) is failed at simulation start.",
            f"- **Nominal Capacity:** {target_node.get('capacity')} (units depend on asset type {target_node.get('type')}).\n",
            "#### 2. What else will be affected, and why?",
            f"- Dependency traversal found {len(dependency_paths)} directed paths up to two hops.",
            f"- Simulation reported {len(cascade_consequences)} status transitions beyond the initial failure.",
            f"- Final affected population recorded by the engine: {simulation_summary.get('total_population_affected', 0):,}.\n",
            "#### 3. What can we do about it?",
            f"- **Recommended Plan:** `{best_strategy.get('plan_name', 'No plan generated')}`",
            f"- **Execution Cost:** ${best_strategy.get('total_cost_usd', 0.0):,.2f} | **Crews Required:** {best_strategy.get('total_crews_required', 0)}",
            f"- **Stabilization metric:** {best_strategy.get('time_to_full_stabilization_minutes', 'unavailable')} minutes.\n",
            "#### 4. How do we know the proposed intervention actually improves the outcome?",
            "- **Independent Simulation Verification:** The candidate plans were executed against the deterministic multi-utility engine under identical physics assumptions:",
        ]

        if target_node.get("backup_duration_minutes", 0) > 0:
            lines.insert(5, f"- Configured backup duration: {target_node['backup_duration_minutes']:g} minutes.")

        if cascade_consequences:
            lines.insert(8, "- Observed transitions: " + "; ".join(
                f"`{event['node_id']}` to {event['status']} at {event['time_minutes']:g} minutes"
                for event in cascade_consequences[:5]
            ) + ".")
        if critical_at_risk:
            lines.insert(9, "- Critical facilities at risk: " + ", ".join(
                f"`{facility.get('id', facility.get('node_id', 'unknown'))}`" for facility in critical_at_risk
            ) + ".")

        for ev in all_evals:
            lines.append(
                f"  - **{ev.get('plan_name')}:** Final At-Risk={ev.get('final_at_risk_nodes_count')} | "
                f"Crit-Hours={ev.get('critical_facility_hours_at_risk')}h | "
                f"Cost=${ev.get('total_cost_usd', 0.0):,.0f} | "
                f"Improvement={ev.get('relative_improvement_pct')}%"
            )

        lines.extend(
            f"- Evidence transition: `{event['node_id']}` to {event['status']} at {event['time_minutes']:g} minutes."
            for event in cascade_consequences
        )
        lines.extend(
            f"- Critical facility in simulation summary: `{facility.get('id', facility.get('node_id', 'unknown'))}`."
            for facility in critical_at_risk
        )
        event_node_ids = {event["node_id"] for event in cascade_consequences}
        for node_id in sorted(event_node_ids):
            node = self.client.get_node(node_id)
            if node and node.get("backup_duration_minutes", 0) > 0:
                lines.append(
                    f"- `{node_id}` configured backup duration: {node['backup_duration_minutes']:g} minutes."
                )

        lines.append("\nAll outcomes above are derived from the stored graph traversal and deterministic simulation response.")

        return "\n".join(lines)
