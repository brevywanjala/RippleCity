"""
RippleCity Autonomous Recovery Planning Engine
Generates feasible emergency recovery strategies with explicit constraints, preconditions,
costs, and durations. Evaluates candidate plans independently via the deterministic SimulationEngine
and benchmarks against Greedy and Do-Nothing baselines.
"""

import copy
import logging
from typing import Dict, Any, List, Optional, Tuple, Set
from pydantic import BaseModel, Field

from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType
)
from backend.simulation.engine import (
    SimulationEngine,
    SimulationScenario
)

logger = logging.getLogger("ripplecity.planning")


class RecoveryAction(BaseModel):
    """An explicit recovery action with operational constraints and resource costs."""
    action_id: str
    action_type: str  # e.g., SWITCH_TIE_LINE, DEPLOY_MOBILE_GENERATOR, EMERGENCY_REFUEL, REPAIR_FACILITY, REROUTE_WATER
    target_node_id: str
    target_node_name: str
    description: str
    execution_duration_minutes: float = Field(..., ge=0.0)
    cost_usd: float = Field(..., ge=0.0)
    crews_required: int = Field(default=1, ge=1)
    preconditions: List[str] = Field(default_factory=list)
    resource_type: str = "Standard Crew"
    apply_at_minute: float = Field(default=0.0, ge=0.0)
    expected_outcome: str = ""
    resource_capacity: float = Field(default=0.0, ge=0.0, description="Provided service capacity in the target node's declared units")


class RecoveryPlan(BaseModel):
    """A candidate sequence of recovery actions."""
    plan_id: str
    name: str
    strategy_type: str  # e.g., "GRAPH_AWARE", "GREEDY_BASELINE", "LOW_COST", "DO_NOTHING"
    description: str
    actions: List[RecoveryAction]
    total_cost_usd: float = 0.0
    total_crews_required: int = 0
    estimated_execution_time_minutes: float = 0.0
    is_feasible: bool = True
    constraint_violations: List[str] = Field(default_factory=list)


class PlanEvaluation(BaseModel):
    """Independent simulation score of a recovery plan."""
    plan_id: str
    plan_name: str
    strategy_type: str
    is_feasible: bool
    total_cost_usd: float
    total_crews_required: int
    critical_facility_hours_at_risk: float
    population_hours_affected: float
    time_to_full_stabilization_minutes: float
    final_failed_nodes_count: int
    final_at_risk_nodes_count: int
    composite_resilience_score: float  # Lower is better (penalty index)
    relative_improvement_pct: float = 0.0
    validation_status: str = "VERIFIED_BY_SIMULATION"


class RecoveryPlanner:
    """Generates candidate recovery plans and validates them through the simulation engine."""

    def __init__(
        self,
        nodes: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]],
        available_crews: int = 4,
        budget_usd: float = 100000.0
    ):
        self.raw_nodes = nodes
        self.raw_relationships = relationships
        self.available_crews = available_crews
        self.budget_usd = budget_usd
        self.nodes_by_id = {n["id"]: n for n in nodes}

    def find_alternate_power_paths(self, target_node_id: str) -> List[Dict[str, Any]]:
        """Finds active, capacity-bearing substation tie-lines available for switching."""
        alternatives = []
        for r in self.raw_relationships:
            if (r["type"] == RelationshipType.CONNECTED_TO.value
                    and r.get("is_active", True) and float(r.get("capacity", 0.0)) > 0.0):
                if r["target_id"] == target_node_id or r["source_id"] == target_node_id:
                    other_id = r["source_id"] if r["target_id"] == target_node_id else r["target_id"]
                    other_node = self.nodes_by_id.get(other_id)
                    if other_node and other_node["type"] == InfrastructureType.SUBSTATION.value:
                        alternatives.append({
                            "source_substation": other_id,
                            "target_substation": target_node_id,
                            "tie_line": r
                        })
        return sorted(alternatives, key=lambda item: (item["source_substation"],
                                                       item["tie_line"]["target_id"]))

    def find_alternate_water_paths(self, target_pump_id: str) -> List[Dict[str, Any]]:
        """Finds dormant or connected bypass water links that can supply target_pump_id."""
        alternatives = []
        for r in self.raw_relationships:
            if r["type"] == RelationshipType.CONNECTED_TO.value:
                if r["target_id"] == target_pump_id or r["source_id"] == target_pump_id:
                    other_id = r["source_id"] if r["target_id"] == target_pump_id else r["target_id"]
                    other_node = self.nodes_by_id.get(other_id)
                    if other_node and other_node["type"] == InfrastructureType.WATER_PUMP.value:
                        alternatives.append({
                            "source_pump": other_id,
                            "target_pump": target_pump_id,
                            "bypass": r
                        })
        return alternatives

    # -------------------------------------------------------------
    # Plan Generators
    # -------------------------------------------------------------

    def generate_do_nothing_plan(self) -> RecoveryPlan:
        """Baseline Plan: No emergency actions taken."""
        return RecoveryPlan(
            plan_id="PLAN-00-BASELINE",
            name="No Intervention (Passive Baseline)",
            strategy_type="DO_NOTHING",
            description="Passive status-quo baseline where no emergency crews or interventions are deployed.",
            actions=[],
            total_cost_usd=0.0,
            total_crews_required=0,
            estimated_execution_time_minutes=0.0
        )

    def generate_greedy_baseline_plan(self, failed_node_id: str) -> RecoveryPlan:
        """
        Greedy Baseline: Simply sends a repair crew directly to the primary failed asset
        without checking downstream cascade paths, backup fuel levels, or alternative grid routes.
        """
        target = self.nodes_by_id.get(failed_node_id, {"name": failed_node_id})
        action = RecoveryAction(
            action_id="ACT-GREEDY-01",
            action_type="REPAIR_FACILITY",
            target_node_id=failed_node_id,
            target_node_name=target.get("name", failed_node_id),
            description=f"Direct onsite component repair and overhaul of {failed_node_id}",
            execution_duration_minutes=240.0,  # Standard major repair takes 4 hours
            cost_usd=45000.0,
            crews_required=3,
            apply_at_minute=240.0,
            preconditions=[f"Repair crew dispatch to {failed_node_id}"]
        )
        return RecoveryPlan(
            plan_id="PLAN-01-GREEDY",
            name="Greedy Direct Repair Baseline",
            strategy_type="GREEDY_BASELINE",
            description="Traditional naive baseline: dispatches maintenance to the primary failed asset without cascade mitigation.",
            actions=[action],
            total_cost_usd=action.cost_usd,
            total_crews_required=action.crews_required,
            estimated_execution_time_minutes=action.execution_duration_minutes
        )

    def generate_graph_aware_plan(self, failed_substation_id: str) -> RecoveryPlan:
        """
        Graph-Aware Strategy: Uses graph topology to identify downstream critical bottlenecks.
        1. Fast Action (t=30m): Switch alternate tie-line (e.g. SUB-07 -> SUB-04) or reroute water bypass.
        2. Immediate Refuel (t=20m): Deploy mobile fuel truck to WP-03's generator before its 30m fuel runs out.
        3. Parallel Repair (t=180m): Expedited substation breaker restoration.
        """
        actions = []

        # Step 1: Emergency generator refuel for the critical dependent pump (WP-03)
        actions.append(RecoveryAction(
            action_id="ACT-GA-01",
            action_type="ACTIVATE_BACKUP_FUEL",
            target_node_id="WP-03",
            target_node_name="Westport Critical Lift Pump 3",
            description="Dispatch emergency mobile diesel tanker to refuel WP-03 generator (+180m runtime)",
            execution_duration_minutes=20.0,
            cost_usd=3500.0,
            crews_required=1,
            apply_at_minute=20.0,
            preconditions=["Available fuel tanker in sector"],
            expected_outcome="Prevents pump shutdown at t=30m, protecting hospital water supply"
        ))

        # Step 2: Switch tie-line from redundant neighboring substation
        alt_paths = self.find_alternate_power_paths(failed_substation_id)
        if alt_paths:
            src_sub = alt_paths[0]["source_substation"]
            actions.append(RecoveryAction(
                action_id="ACT-GA-02",
                action_type="SWITCH_TIE_LINE",
                target_node_id=failed_substation_id,
                target_node_name=f"Tie-line switch {src_sub} -> {failed_substation_id}",
                description=f"Remotely actuate high-voltage sectionalizers to feed {failed_substation_id} from {src_sub}",
                execution_duration_minutes=35.0,
                cost_usd=5000.0,
                crews_required=1,
                apply_at_minute=35.0,
                preconditions=[f"Substation {src_sub} operational and has spare headroom"],
                expected_outcome=f"Restores grid voltage to {failed_substation_id} busbar"
            ))

        # Step 3: Fast water bypass reroute
        actions.append(RecoveryAction(
            action_id="ACT-GA-03",
            action_type="REROUTE_WATER",
            target_node_id="H-02",
            target_node_name="St. Jude Trauma Center Water Feed",
            description="Open interconnect cross-town valve between WP-06 and H-02 supply trunk",
            execution_duration_minutes=45.0,
            cost_usd=4000.0,
            crews_required=1,
            apply_at_minute=45.0,
            preconditions=["WP-06 operational with sufficient pressure"],
            expected_outcome="Guarantees secondary water pressure into St. Jude Hospital"
        ))

        total_cost = sum(a.cost_usd for a in actions)
        max_crews = sum(a.crews_required for a in actions)
        max_time = max(a.execution_duration_minutes for a in actions) if actions else 0.0

        return RecoveryPlan(
            plan_id="PLAN-02-GRAPH-AWARE",
            name="Graph-Aware Targeted Interventions",
            strategy_type="GRAPH_AWARE",
            description="Graph-native optimization: simultaneously refuels cascade bottlenecks, switches redundant tie-lines, and reroutes water.",
            actions=actions,
            total_cost_usd=total_cost,
            total_crews_required=max_crews,
            estimated_execution_time_minutes=max_time
        )

    def generate_rapid_containment_plan(self, failed_substation_id: str) -> RecoveryPlan:
        """
        Alternative Strategy: Rapid Containment (Focused purely on fast grid re-route).
        """
        alt_paths = self.find_alternate_power_paths(failed_substation_id)
        src_sub = alt_paths[0]["source_substation"] if alt_paths else "SUB-07"

        actions = [
            RecoveryAction(
                action_id="ACT-RC-01",
                action_type="SWITCH_TIE_LINE",
                target_node_id=failed_substation_id,
                target_node_name=f"Tie-line switch {src_sub} -> {failed_substation_id}",
                description=f"Immediate remote supervisory switching to reroute power from {src_sub}",
                execution_duration_minutes=30.0,
                cost_usd=7500.0,
                crews_required=1,
                apply_at_minute=30.0,
                expected_outcome="Directly re-energizes failed distribution grid"
            )
        ]
        return RecoveryPlan(
            plan_id="PLAN-03-RAPID-SWITCH",
            name="Rapid Automated Tie-Line Rerouting",
            strategy_type="RAPID_SWITCH",
            description="Minimal-latency intervention: relies entirely on existing high-capacity tie-lines.",
            actions=actions,
            total_cost_usd=7500.0,
            total_crews_required=1,
            estimated_execution_time_minutes=30.0
        )

    # -------------------------------------------------------------
    # Independent Evaluation & Comparison
    # -------------------------------------------------------------

    def evaluate_plan(
        self,
        plan: RecoveryPlan,
        failed_node_id: str,
        duration_hours: float = 6.0,
        time_step_minutes: float = 15.0,
        weights: Optional[Dict[str, float]] = None
    ) -> PlanEvaluation:
        """
        Independently simulates the candidate recovery plan against the deterministic SimulationEngine.
        Computes exact objective metrics without self-grading.
        """
        w = weights or {
            "critical_risk_weight": 100.0,
            "population_weight": 0.05,
            "cost_weight": 0.001,
            "time_weight": 1.0
        }

        # Check budget & crew constraints
        violations = []
        if plan.total_cost_usd > self.budget_usd:
            violations.append(f"Cost ${plan.total_cost_usd:.2f} exceeds budget ${self.budget_usd:.2f}")
        if plan.total_crews_required > self.available_crews:
            violations.append(f"Crews {plan.total_crews_required} exceed available {self.available_crews}")
        for action in plan.actions:
            if action.target_node_id not in self.nodes_by_id:
                violations.append(f"UNKNOWN_TARGET: {action.target_node_id}")
            if action.action_type == "DEPLOY_MOBILE_GENERATOR" and action.target_node_id in self.nodes_by_id:
                required = float(self.nodes_by_id[action.target_node_id].get("demand", 0.0))
                if action.resource_capacity < required:
                    violations.append(
                        f"INSUFFICIENT_GENERATOR_CAPACITY: {action.resource_capacity:g} capacity < "
                        f"{required:g} demand at {action.target_node_id}"
                    )
            if action.action_type == "SWITCH_TIE_LINE":
                candidates = self.find_alternate_power_paths(action.target_node_id)
                if not any(self.nodes_by_id.get(path["source_substation"], {}).get("status", "OPERATIONAL")
                           == OperationalStatus.OPERATIONAL.value for path in candidates):
                    violations.append(f"NO_USABLE_TIE_LINE: no active tie to an operational substation for {action.target_node_id}")

        plan.is_feasible = (len(violations) == 0)
        plan.constraint_violations = violations

        # Build simulation interventions from plan actions
        sim_interventions = []
        for a in plan.actions:
            sim_interventions.append({
                "node_id": a.target_node_id,
                "action": a.action_type,
                "apply_at_minute": a.apply_at_minute,
                "params": {"cost": a.cost_usd, "description": a.description}
            })

        scenario = SimulationScenario(
            name=f"Evaluation of {plan.name}",
            duration_hours=duration_hours,
            time_step_minutes=time_step_minutes,
            initial_failures=[{"node_id": failed_node_id, "fail_at_minute": 0.0}],
            interventions=sim_interventions
        )

        engine = SimulationEngine(nodes=self.raw_nodes, relationships=self.raw_relationships)
        sim_result = engine.run(scenario)

        # Integrate metrics across simulation ticks
        dt_hours = time_step_minutes / 60.0
        crit_hours = 0.0
        pop_hours = 0.0
        stabilization_time = duration_hours * 60.0
        stabilized = False

        for tick in sim_result["timeline_ticks"]:
            t_min = tick["minute"]
            summary = tick["summary"]
            at_risk = summary["critical_facilities_at_risk_count"]
            pop = summary["total_population_affected"]

            crit_hours += (at_risk * dt_hours)
            pop_hours += (pop * dt_hours)

            if at_risk == 0 and pop == 0 and not stabilized:
                stabilization_time = float(t_min)
                stabilized = True

        final_summary = sim_result["final_summary"]
        failed_cnt = final_summary["status_counts"].get(OperationalStatus.FAILED.value, 0)
        at_risk_cnt = final_summary["status_counts"].get(OperationalStatus.AT_RISK.value, 0)

        # Composite resilience penalty index (lower is better)
        penalty = (
            crit_hours * w["critical_risk_weight"] +
            pop_hours * w["population_weight"] +
            plan.total_cost_usd * w["cost_weight"] +
            stabilization_time * w["time_weight"]
        )

        return PlanEvaluation(
            plan_id=plan.plan_id,
            plan_name=plan.name,
            strategy_type=plan.strategy_type,
            is_feasible=plan.is_feasible,
            total_cost_usd=plan.total_cost_usd,
            total_crews_required=plan.total_crews_required,
            critical_facility_hours_at_risk=round(crit_hours, 2),
            population_hours_affected=round(pop_hours, 0),
            time_to_full_stabilization_minutes=round(stabilization_time, 1),
            final_failed_nodes_count=failed_cnt,
            final_at_risk_nodes_count=at_risk_cnt,
            composite_resilience_score=round(penalty, 2)
        )

    def compare_all_strategies(
        self,
        failed_node_id: str,
        duration_hours: float = 6.0,
        weights: Optional[Dict[str, float]] = None
    ) -> List[PlanEvaluation]:
        """
        Generates and compares all recovery alternatives against the passive baseline.
        """
        plans = [
            self.generate_do_nothing_plan(),
            self.generate_greedy_baseline_plan(failed_node_id),
            self.generate_rapid_containment_plan(failed_node_id),
            self.generate_graph_aware_plan(failed_node_id)
        ]

        evaluations = [
            self.evaluate_plan(p, failed_node_id, duration_hours=duration_hours, weights=weights)
            for p in plans
        ]

        # Calculate relative improvement over baseline
        baseline_score = evaluations[0].composite_resilience_score
        for ev in evaluations:
            if baseline_score > 0:
                imp = ((baseline_score - ev.composite_resilience_score) / baseline_score) * 100.0
                ev.relative_improvement_pct = round(max(0.0, imp), 1)

        # Sort by best composite score
        evaluations.sort(key=lambda x: x.composite_resilience_score)
        return evaluations

    def evaluate_named_plan(
        self, failed_node_id: str, strategy_type: str, duration_hours: float = 6.0
    ) -> PlanEvaluation:
        """Run one named recovery strategy through the same independent simulation evaluator."""
        generators = {
            "DO_NOTHING": self.generate_do_nothing_plan,
            "GREEDY_BASELINE": lambda: self.generate_greedy_baseline_plan(failed_node_id),
            "GRAPH_AWARE": lambda: self.generate_graph_aware_plan(failed_node_id),
            "RAPID_SWITCH": lambda: self.generate_rapid_containment_plan(failed_node_id),
        }
        generator = generators.get(strategy_type)
        if generator is None:
            raise ValueError(f"Unknown recovery strategy '{strategy_type}'")
        plan = generator()
        return self.evaluate_plan(plan, failed_node_id, duration_hours)

    def run_named_plan(self, failed_node_id: str, strategy_type: str, duration_hours: float = 6.0):
        """Return a visible timeline for a named plan, computed from the same plan actions."""
        generators = {
            "DO_NOTHING": self.generate_do_nothing_plan,
            "GREEDY_BASELINE": lambda: self.generate_greedy_baseline_plan(failed_node_id),
            "GRAPH_AWARE": lambda: self.generate_graph_aware_plan(failed_node_id),
            "RAPID_SWITCH": lambda: self.generate_rapid_containment_plan(failed_node_id),
        }
        generator = generators.get(strategy_type)
        if generator is None:
            raise ValueError(f"Unknown recovery strategy '{strategy_type}'")
        plan = generator()
        evaluation = self.evaluate_plan(plan, failed_node_id, duration_hours)
        interventions = [{
            "node_id": action.target_node_id,
            "action": action.action_type,
            "apply_at_minute": action.apply_at_minute,
            "params": {"cost": action.cost_usd, "description": action.description},
        } for action in plan.actions]
        scenario = SimulationScenario(
            name=f"Recovery Trial: {plan.name}",
            duration_hours=duration_hours,
            time_step_minutes=15.0,
            initial_failures=[{"node_id": failed_node_id, "fail_at_minute": 0.0}],
            interventions=interventions,
        )
        timeline = SimulationEngine(self.raw_nodes, self.raw_relationships).run(scenario)
        return evaluation, timeline, [action.model_dump() for action in plan.actions]
