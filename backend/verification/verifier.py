"""Independent feasibility gate and outcome simulator for recovery proposals."""

from typing import Any, Dict

from backend.planning.recovery_planner import RecoveryPlan
from backend.simulation.engine import SimulationEngine, SimulationScenario


class RecoveryVerifier:
    def __init__(self, nodes, relationships, available_crews: int = 4,
                 budget_usd: float = 100_000.0):
        self.nodes = {node["id"]: node for node in nodes}
        self.relationships = relationships
        self.available_crews = available_crews
        self.budget_usd = budget_usd

    def verify(self, plan: RecoveryPlan, failed_node_id: str,
               duration_hours: float = 6.0) -> Dict[str, Any]:
        violations = []
        if failed_node_id not in self.nodes:
            violations.append({"code": "UNKNOWN_FAILURE_TARGET", "message": failed_node_id})
        if plan.total_cost_usd > self.budget_usd:
            violations.append({"code": "BUDGET_EXCEEDED", "message": f"{plan.total_cost_usd:g} > {self.budget_usd:g} USD"})
        if plan.total_crews_required > self.available_crews:
            violations.append({"code": "CREWS_EXCEEDED", "message": f"{plan.total_crews_required} > {self.available_crews}"})
        for action in plan.actions:
            target = self.nodes.get(action.target_node_id)
            if target is None:
                violations.append({"code": "UNKNOWN_ACTION_TARGET", "message": action.target_node_id})
                continue
            if action.apply_at_minute > duration_hours * 60:
                violations.append({"code": "ACTION_AFTER_HORIZON", "message": action.action_id})
            if action.action_type == "DEPLOY_MOBILE_GENERATOR":
                required = float(target.get("demand", 0.0))
                if action.resource_capacity < required:
                    violations.append({
                        "code": "INSUFFICIENT_GENERATOR_CAPACITY",
                        "message": (f"{action.resource_capacity:g} capacity is below "
                                    f"{required:g} demand for {target['id']}"),
                        "target_node_id": target["id"],
                        "provided_capacity": action.resource_capacity,
                        "required_capacity": required,
                    })
            if action.action_type == "SWITCH_TIE_LINE":
                has_usable_tie = any(
                    rel.get("type") == "CONNECTED_TO" and rel.get("is_active", True)
                    and float(rel.get("capacity", 0.0)) > 0.0
                    and action.target_node_id in {rel.get("source_id"), rel.get("target_id")}
                    and (other := self.nodes.get(
                        rel.get("target_id") if rel.get("source_id") == action.target_node_id
                        else rel.get("source_id")
                    )) is not None
                    and other.get("type") == "Substation"
                    and other.get("status", "OPERATIONAL") == "OPERATIONAL"
                    for rel in self.relationships
                )
                if not has_usable_tie:
                    violations.append({"code": "NO_USABLE_TIE_LINE",
                                       "message": f"No active tie to an operational substation for {action.target_node_id}",
                                       "target_node_id": action.target_node_id})
        if violations:
            return {"accepted": False, "plan_id": plan.plan_id, "violations": violations,
                    "simulation": None}

        interventions = [{
            "node_id": action.target_node_id, "action": action.action_type,
            "apply_at_minute": action.apply_at_minute,
            "params": {"cost": action.cost_usd, "description": action.description,
                       "refuel_minutes": action.resource_capacity},
        } for action in plan.actions]
        simulation = SimulationEngine(list(self.nodes.values()), self.relationships).run(
            SimulationScenario(
                name=f"Verified plan: {plan.name}", duration_hours=duration_hours,
                initial_failures=[{"node_id": failed_node_id, "fail_at_minute": 0.0}],
                interventions=interventions,
            )
        )
        return {"accepted": True, "plan_id": plan.plan_id, "violations": [],
                "simulation": simulation}
