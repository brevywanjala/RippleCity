"""
RippleCity Persistent Relate Graph Client
Handles persistent embedded Relate DB storage, Cypher execution, schema integrity, and graph queries.
"""

import os
import sys
import threading
import logging
import json
import uuid
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone

import relate
from backend.graph.schema import (
    InfrastructureType,
    OperationalStatus,
    RelationshipType,
    NodeModel,
    RelationshipModel,
    validate_relationship_integrity,
)

logger = logging.getLogger("ripplecity.graph")


def _extract_node_props(node_obj, extra_labels=None) -> Dict[str, Any]:
    """Helper to cleanly extract properties and labels from a Relate Node object or dict."""
    if node_obj is None:
        return {}
    if hasattr(node_obj, "properties"):
        data = dict(node_obj.properties)
        labels = list(getattr(node_obj, "labels", []))
        data["labels"] = labels if labels else (extra_labels or [])
        return data
    elif isinstance(node_obj, dict):
        data = dict(node_obj)
        if extra_labels and "labels" not in data:
            data["labels"] = extra_labels
        return data
    return {}


def _parse_infra_type(val: Any) -> InfrastructureType:
    if isinstance(val, InfrastructureType):
        return val
    s = str(val).replace("InfrastructureType.", "")
    for member in InfrastructureType:
        if member.value == s or member.name == s:
            return member
    return InfrastructureType(s)


class RelateGraphClient:
    """Thread-safe persistent graph store client using embedded Relate."""

    def __init__(self, db_path: str = "./data/ripplecity.relate", read_only: bool = False):
        self.db_path = db_path
        self.read_only = read_only
        self._lock = threading.RLock()
        self._conn = None
        self._ensure_dir()
        self._connect()

    def _ensure_dir(self):
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)

    def _connect(self):
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except Exception:
                    pass
            logger.info(f"Opening Relate DB at: {self.db_path} (read_only={self.read_only})")
            self._conn = relate.connect(self.db_path, read_only=self.read_only)

    def close(self):
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.flush()
                    self._conn.close()
                except Exception as e:
                    logger.warning(f"Error closing Relate connection: {e}")
                finally:
                    self._conn = None

    def flush(self):
        with self._lock:
            if self._conn and not self.read_only:
                try:
                    self._conn.flush()
                except Exception as e:
                    logger.warning(f"Error flushing Relate connection: {e}")

    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Executes a Cypher query and returns records as a list of dicts."""
        with self._lock:
            if self._conn is None:
                self._connect()
            cur = self._conn.execute(query, params or {})
            rows = cur.fetchall()
            return [dict(r) for r in rows]

    def execute_write(self, query: str, params: Optional[Dict[str, Any]] = None) -> None:
        """Executes a Cypher write query, commits, and flushes."""
        if self.read_only:
            raise PermissionError("Cannot execute write queries in read-only mode")
        with self._lock:
            if self._conn is None:
                self._connect()
            self._conn.execute(query, params or {})
            self._conn.commit()
            self._conn.flush()

    def init_schema(self):
        """Initializes schema and baseline constraints."""
        # Relate supports Cypher 25 schema constraints/indexes where available
        logger.info("Initializing Relate graph schema...")
        # Baseline check query
        self.execute_query("MATCH (n) RETURN count(n) AS cnt")

    def list_simulation_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        rows = self.execute_query(
            """MATCH (r:AgentSimulationRun) RETURN r.id AS id,
               r.scenario_id AS scenario_id, r.graph_version AS graph_version,
               r.scenario_name AS scenario_name, r.duration_hours AS duration_hours,
               r.time_step_minutes AS time_step_minutes, r.created_at AS created_at
               ORDER BY r.created_at DESC LIMIT $limit""",
            {"limit": max(1, min(int(limit), 100))},
        )
        return [dict(row) for row in rows]

    # -------------------------------------------------------------
    # Node Operations
    # -------------------------------------------------------------

    def add_node(self, node: NodeModel) -> bool:
        """Inserts or updates an infrastructure node with full schema properties."""
        now = datetime.now(timezone.utc).isoformat()
        node_data = node.model_dump(mode="json")
        node_data["last_updated"] = node_data.get("last_updated") or now
        node_data["type"] = node.type.value
        node_data["status"] = node.status.value
        label = node.type.value

        query = f"""
        MERGE (n:{label} {{id: $id}})
        SET n.name = $name,
            n.type = $type,
            n.status = $status,
            n.capacity = $capacity,
            n.demand = $demand,
            n.lat = $lat,
            n.lng = $lng,
            n.criticality = $criticality,
            n.has_backup = $has_backup,
            n.backup_duration_minutes = $backup_duration_minutes,
            n.backup_fuel_level = $backup_fuel_level,
            n.failure_propagation_delay_minutes = $failure_propagation_delay_minutes,
            n.service_threshold = $service_threshold,
            n.population_served = $population_served,
            n.district = $district,
            n.source = $source,
            n.confidence = $confidence,
            n.last_updated = $last_updated
        """
        self.execute_write(query, node_data)
        return True

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single node by its unique ID."""
        query = "MATCH (n {id: $id}) RETURN n, labels(n) AS labels"
        rows = self.execute_query(query, {"id": node_id})
        if not rows:
            return None
        node_obj = rows[0].get("n")
        labels = rows[0].get("labels", [])
        return _extract_node_props(node_obj, labels)

    def update_node_status(self, node_id: str, status: OperationalStatus) -> bool:
        """Quickly updates operational status of a node."""
        query = "MATCH (n {id: $id}) SET n.status = $status, n.last_updated = $now"
        now = datetime.now(timezone.utc).isoformat()
        self.execute_write(query, {"id": node_id, "status": status.value, "now": now})
        return True

    def set_node_capacity(self, node_id: str, capacity: float) -> bool:
        self.execute_write(
            "MATCH (n {id:$id}) SET n.capacity=$capacity, n.last_updated=$now",
            {"id": node_id, "capacity": float(capacity), "now": datetime.now(timezone.utc).isoformat()},
        )
        return True

    def set_relationship_active(self, source_id: str, rel_type: str, target_id: str, active: bool) -> bool:
        if rel_type not in {item.value for item in RelationshipType}:
            raise ValueError(f"Unsupported relationship type '{rel_type}'")
        self.execute_write(
            f"MATCH (s {{id:$source_id}})-[r:{rel_type}]->(t {{id:$target_id}}) SET r.is_active=$active, r.source='what_if_user', r.last_updated=$now",
            {"source_id": source_id, "target_id": target_id, "active": bool(active), "now": datetime.now(timezone.utc).isoformat()},
        )
        return True

    def delete_node(self, node_id: str) -> bool:
        """Deletes a node and any connected relationships."""
        query = "MATCH (n {id: $id}) DETACH DELETE n"
        self.execute_write(query, {"id": node_id})
        return True

    def get_all_nodes(self) -> List[Dict[str, Any]]:
        """Returns all infrastructure nodes in the graph."""
        query = "MATCH (n) RETURN n, labels(n) AS labels ORDER BY n.id ASC"
        rows = self.execute_query(query)
        result = []
        for r in rows:
            node_obj = r.get("n")
            labels = r.get("labels", [])
            extracted = _extract_node_props(node_obj, labels)
            if extracted and extracted.get("type") in {item.value for item in InfrastructureType}:
                result.append(extracted)
        return result

    def record_investigation(self, report: Dict[str, Any]) -> str:
        """Persist an auditable agent trace alongside (but separate from) city assets."""
        investigation_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        target = report.get("target_asset", {})
        self.execute_write(
            """CREATE (i:AgentInvestigation {id:$id, query:$query, target_id:$target_id,
               target_name:$target_name, explanation:$explanation, created_at:$created_at})""",
            {"id": investigation_id, "query": report.get("query", ""),
             "target_id": target.get("id", ""), "target_name": target.get("name", ""),
             "explanation": report.get("synthesized_explanation", ""), "created_at": now},
        )
        target_id = target.get("id")
        if target_id:
            self.execute_write(
                """MATCH (i:AgentInvestigation {id:$id}), (a {id:$target_id})
                   CREATE (i)-[:INVESTIGATES_ASSET]->(a)""",
                {"id": investigation_id, "target_id": target_id},
            )
        for index, statement in enumerate(report.get("evidence_chain", [])):
            evidence_id = f"{investigation_id}:evidence:{index}"
            self.execute_write(
                """MATCH (i:AgentInvestigation {id:$id})
                   CREATE (e:AgentEvidence {id:$evidence_id, statement:$statement, ordinal:$ordinal})
                   CREATE (i)-[:HAS_EVIDENCE]->(e)""",
                {"id": investigation_id, "evidence_id": evidence_id,
                 "statement": str(statement), "ordinal": index},
            )
        sim_id = f"{investigation_id}:simulation"
        self.execute_write(
            """MATCH (i:AgentInvestigation {id:$id})
               CREATE (s:AgentSimulation {id:$sim_id, duration_hours:$duration,
                 cascade_count:$cascade_count, critical_at_risk_count:$risk_count})
               CREATE (i)-[:HAS_SIMULATION]->(s)""",
            {"id": investigation_id, "sim_id": sim_id,
             "duration": report.get("duration_hours", 0),
             "cascade_count": len(report.get("cascading_consequences", [])),
             "risk_count": len(report.get("critical_facilities_at_risk", []))},
        )
        plan_ids = []
        for index, plan in enumerate(report.get("strategy_comparisons", [])):
            plan_id = f"{investigation_id}:plan:{index}"
            plan_ids.append(plan_id)
            self.execute_write(
                """MATCH (i:AgentInvestigation {id:$id})
                   CREATE (p:AgentPlanEvaluation {id:$plan_id, plan_name:$name,
                     feasible:$feasible, cost_usd:$cost, improvement_pct:$improvement,
                     recommended:$recommended, details_json:$details})
                   CREATE (i)-[:EVALUATED_PLAN]->(p)""",
                {"id": investigation_id, "plan_id": plan_id,
                 "name": plan.get("plan_name", "Unnamed plan"),
                 "feasible": bool(plan.get("is_feasible", plan.get("feasible", False))),
                 "cost": float(plan.get("total_cost_usd") or 0),
                 "improvement": float(plan.get("relative_improvement_pct") or 0),
                 "recommended": index == 0, "details": json.dumps(plan, default=str)},
            )
        if plan_ids:
            self.execute_write(
                """MATCH (i:AgentInvestigation {id:$id}), (p:AgentPlanEvaluation {id:$plan_id})
                   CREATE (i)-[:RECOMMENDS_PLAN]->(p)""",
                {"id": investigation_id, "plan_id": plan_ids[0]},
            )
        return investigation_id

    def list_investigations(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self.execute_query(
            """MATCH (i:AgentInvestigation) RETURN i.id AS id, i.query AS query,
               i.target_id AS target_id, i.target_name AS target_name, i.created_at AS created_at
               ORDER BY i.created_at DESC LIMIT $limit""", {"limit": limit}
        )

    def get_investigation(self, investigation_id: str) -> Optional[Dict[str, Any]]:
        rows = self.execute_query(
            """MATCH (i:AgentInvestigation {id:$id}) RETURN i.id AS id, i.query AS query,
               i.target_id AS target_id, i.target_name AS target_name, i.explanation AS explanation,
               i.created_at AS created_at""", {"id": investigation_id}
        )
        if not rows:
            return None
        report = dict(rows[0])
        report["evidence"] = self.execute_query(
            """MATCH (i:AgentInvestigation {id:$id})-[:HAS_EVIDENCE]->(e:AgentEvidence)
               RETURN e.id AS id, e.statement AS statement, e.ordinal AS ordinal ORDER BY e.ordinal""",
            {"id": investigation_id},
        )
        report["simulation"] = next(iter(self.execute_query(
            """MATCH (i:AgentInvestigation {id:$id})-[:HAS_SIMULATION]->(s:AgentSimulation)
               RETURN s.id AS id, s.duration_hours AS duration_hours, s.cascade_count AS cascade_count,
               s.critical_at_risk_count AS critical_at_risk_count""", {"id": investigation_id}
        )), None)
        report["plans"] = self.execute_query(
            """MATCH (i:AgentInvestigation {id:$id})-[:EVALUATED_PLAN]->(p:AgentPlanEvaluation)
               RETURN p.id AS id, p.plan_name AS plan_name, p.feasible AS feasible, p.cost_usd AS cost_usd,
               p.improvement_pct AS improvement_pct, p.recommended AS recommended,
               p.details_json AS details_json ORDER BY p.recommended DESC""", {"id": investigation_id}
        )
        return report

    def record_scenario_branch(self, parent_graph_version: str, graph_version: str,
                               scenario_id: str, changes: Dict[str, Any]) -> str:
        """Persist an immutable branch manifest without modifying infrastructure assets."""
        branch_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        change_records = json.dumps(changes, sort_keys=True, default=str)
        self.execute_write(
            """CREATE (b:AgentScenarioBranch {id:$id, parent_graph_version:$parent,
               graph_version:$graph_version, scenario_id:$scenario_id, changes_json:$changes,
               created_at:$created_at})""",
            {"id": branch_id, "parent": parent_graph_version, "graph_version": graph_version,
             "scenario_id": scenario_id, "changes": change_records, "created_at": created_at},
        )
        return branch_id

    def record_simulation_run(self, simulation: Dict[str, Any], branch_id: Optional[str] = None) -> str:
        """Append a complete deterministic event history for later inspection and replay proof."""
        run_id = str(uuid.uuid4())
        self.execute_write(
            """CREATE (r:AgentSimulationRun {id:$id, scenario_id:$scenario_id,
               graph_version:$graph_version, scenario_name:$scenario_name,
               event_history_json:$events, final_summary_json:$summary,
               duration_hours:$duration, time_step_minutes:$step, created_at:$created_at})""",
            {"id": run_id, "scenario_id": simulation.get("scenario_id", ""),
             "graph_version": simulation.get("graph_version", ""),
             "scenario_name": simulation.get("scenario_name", ""),
             "events": json.dumps(simulation.get("events", []), sort_keys=True, default=str),
             "summary": json.dumps(simulation.get("final_summary", {}), sort_keys=True, default=str),
             "duration": simulation.get("duration_hours", 0),
             "step": simulation.get("time_step_minutes", 0),
             "created_at": datetime.now(timezone.utc).isoformat()},
        )
        if branch_id:
            self.execute_write(
                """MATCH (b:AgentScenarioBranch {id:$branch_id}), (r:AgentSimulationRun {id:$run_id})
                   CREATE (b)-[:HAS_RUN]->(r)""",
                {"branch_id": branch_id, "run_id": run_id},
            )
        return run_id

    def get_simulation_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        rows = self.execute_query(
            """MATCH (r:AgentSimulationRun {id:$id}) RETURN r.id AS id,
               r.scenario_id AS scenario_id, r.graph_version AS graph_version,
               r.scenario_name AS scenario_name, r.event_history_json AS event_history_json,
               r.final_summary_json AS final_summary_json, r.duration_hours AS duration_hours,
               r.time_step_minutes AS time_step_minutes, r.created_at AS created_at""",
            {"id": run_id},
        )
        if not rows:
            return None
        result = dict(rows[0])
        result["events"] = json.loads(result.pop("event_history_json"))
        result["final_summary"] = json.loads(result.pop("final_summary_json"))
        return result

    def record_verification(self, failed_node_id: str, plan: Dict[str, Any],
                            verification: Dict[str, Any], graph_version: str,
                            run_id: Optional[str] = None) -> str:
        """Persist the independent decision, proposed actions, and verified outcome in Relate."""
        verification_id = str(uuid.uuid4())
        plan_id = str(uuid.uuid4())
        outcome_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        simulation = verification.get("simulation")
        self.execute_write(
            """CREATE (v:AgentVerification {id:$id, plan_id:$plan_id,
               accepted:$accepted, failed_node_id:$failed_node_id,
               graph_version:$graph_version, violations_json:$violations,
               created_at:$created_at})""",
            {"id": verification_id, "plan_id": plan.get("plan_id", ""),
             "accepted": bool(verification.get("accepted")),
             "failed_node_id": failed_node_id, "graph_version": graph_version,
             "violations": json.dumps(verification.get("violations", []), sort_keys=True),
             "created_at": created_at},
        )
        self.execute_write(
            """CREATE (p:AgentCandidatePlan {id:$id, external_plan_id:$external_id,
               name:$name, strategy_type:$strategy, description:$description,
               plan_json:$plan_json, created_at:$created_at})""",
            {"id": plan_id, "external_id": plan.get("plan_id", ""),
             "name": plan.get("name", "Candidate plan"),
             "strategy": plan.get("strategy_type", "UNKNOWN"),
             "description": plan.get("description", ""),
             "plan_json": json.dumps(plan, sort_keys=True, default=str),
             "created_at": created_at},
        )
        self.execute_write(
            """MATCH (v:AgentVerification {id:$verification_id}),
               (p:AgentCandidatePlan {id:$plan_id}) CREATE (v)-[:EVALUATED]->(p)""",
            {"verification_id": verification_id, "plan_id": plan_id},
        )
        self.execute_write(
            """MATCH (v:AgentVerification {id:$verification_id}), (n {id:$failed_node_id})
               CREATE (v)-[:INVESTIGATES]->(n)""",
            {"verification_id": verification_id, "failed_node_id": failed_node_id},
        )
        for index, action in enumerate(plan.get("actions", [])):
            action_record_id = str(uuid.uuid4())
            self.execute_write(
                """MATCH (p:AgentCandidatePlan {id:$plan_id})
                   CREATE (a:AgentRecoveryAction {id:$id, action_id:$action_id,
                   action_type:$action_type, target_node_id:$target_node_id,
                   apply_at_minute:$apply_at_minute, action_json:$action_json,
                   ordinal:$ordinal}) CREATE (p)-[:CONTAINS_ACTION]->(a)""",
                {"plan_id": plan_id, "id": action_record_id,
                 "action_id": action.get("action_id", f"action-{index}"),
                 "action_type": action.get("action_type", "UNKNOWN"),
                 "target_node_id": action.get("target_node_id", ""),
                 "apply_at_minute": float(action.get("apply_at_minute", 0)),
                 "action_json": json.dumps(action, sort_keys=True, default=str),
                 "ordinal": index},
            )
            if action.get("target_node_id"):
                self.execute_write(
                    """MATCH (a:AgentRecoveryAction {id:$action_id}), (n {id:$target_id})
                       CREATE (a)-[:TARGETS]->(n)""",
                    {"action_id": action_record_id, "target_id": action["target_node_id"]},
                )
        if simulation is not None:
            summary = simulation.get("final_summary", {})
            self.execute_write(
                """CREATE (o:AgentOutcome {id:$id, accepted:true,
                   simulation_scenario_id:$scenario_id, graph_version:$graph_version,
                   summary_json:$summary, event_history_json:$events, created_at:$created_at})""",
                {"id": outcome_id, "scenario_id": simulation.get("scenario_id", ""),
                 "graph_version": graph_version,
                 "summary": json.dumps(summary, sort_keys=True, default=str),
                 "events": json.dumps(simulation.get("events", []), sort_keys=True, default=str),
                 "created_at": created_at},
            )
            self.execute_write(
                """MATCH (v:AgentVerification {id:$verification_id}),
                   (o:AgentOutcome {id:$outcome_id}) CREATE (v)-[:PRODUCED_OUTCOME]->(o)""",
                {"verification_id": verification_id, "outcome_id": outcome_id},
            )
            if run_id:
                self.execute_write(
                    """MATCH (v:AgentVerification {id:$verification_id}),
                       (r:AgentSimulationRun {id:$run_id}) CREATE (v)-[:VERIFIED_BY]->(r)""",
                    {"verification_id": verification_id, "run_id": run_id},
                )
        else:
            self.execute_write(
                """MATCH (v:AgentVerification {id:$verification_id})
                   CREATE (o:AgentOutcome {id:$outcome_id, accepted:false,
                   summary_json:$summary, created_at:$created_at})
                   CREATE (v)-[:PRODUCED_OUTCOME]->(o)""",
                {"verification_id": verification_id, "outcome_id": outcome_id,
                 "summary": json.dumps({"violations": verification.get("violations", [])}, sort_keys=True),
                 "created_at": created_at},
            )
        return verification_id

    def get_verification(self, verification_id: str) -> Optional[Dict[str, Any]]:
        rows = self.execute_query(
            """MATCH (v:AgentVerification {id:$id})-[:EVALUATED]->(p:AgentCandidatePlan)
               OPTIONAL MATCH (v)-[:PRODUCED_OUTCOME]->(o:AgentOutcome)
               OPTIONAL MATCH (v)-[:VERIFIED_BY]->(r:AgentSimulationRun)
               RETURN v.id AS verification_id, v.plan_id AS plan_id,
               v.accepted AS accepted, v.failed_node_id AS failed_node_id,
               v.graph_version AS graph_version, v.violations_json AS violations_json,
               v.created_at AS created_at, p.plan_json AS plan_json,
               o.summary_json AS summary_json, o.event_history_json AS event_history_json,
               r.id AS run_id""",
            {"id": verification_id},
        )
        if not rows:
            return None
        result = dict(rows[0])
        result["violations"] = json.loads(result.pop("violations_json") or "[]")
        result["plan"] = json.loads(result.pop("plan_json") or "{}")
        result["outcome"] = json.loads(result.pop("summary_json") or "{}")
        result["events"] = json.loads(result.pop("event_history_json") or "[]")
        action_rows = self.execute_query(
            """MATCH (v:AgentVerification {id:$id})-[:EVALUATED]->
               (:AgentCandidatePlan)-[:CONTAINS_ACTION]->(a:AgentRecoveryAction)
               RETURN a.action_json AS action_json ORDER BY a.ordinal""",
            {"id": verification_id},
        )
        result["actions"] = [json.loads(row["action_json"]) for row in action_rows]
        return result

    # -------------------------------------------------------------
    # Relationship Operations
    # -------------------------------------------------------------

    def add_relationship(self, rel: RelationshipModel, validate_domain: bool = True) -> Tuple[bool, str]:
        """Inserts a relationship between two nodes with integrity validation and provenance."""
        # 1. Referential integrity: check source and target exist
        source_node = self.get_node(rel.source_id)
        if not source_node:
            return False, f"Source node '{rel.source_id}' does not exist"

        target_node = self.get_node(rel.target_id)
        if not target_node:
            return False, f"Target node '{rel.target_id}' does not exist"

        # 2. Domain constraint validation
        if validate_domain:
            raw_s = source_node.get("type") or (source_node.get("labels", ["PowerStation"])[0])
            raw_t = target_node.get("type") or (target_node.get("labels", ["Substation"])[0])
            source_type = _parse_infra_type(raw_s)
            target_type = _parse_infra_type(raw_t)
            is_valid, reason = validate_relationship_integrity(source_type, rel.type, target_type)
            if not is_valid:
                return False, f"Domain integrity violation: {reason}"

        now = datetime.now(timezone.utc).isoformat()
        rel_type = rel.type.value
        params = {
            "source_id": rel.source_id,
            "target_id": rel.target_id,
            "capacity": rel.capacity,
            "flow": rel.flow,
            "propagation_delay_minutes": rel.propagation_delay_minutes,
            "redundancy_level": rel.redundancy_level,
            "is_active": rel.is_active,
            "source": rel.source,
            "confidence": rel.confidence,
            "status": rel.status,
            "last_updated": rel.last_updated or now
        }

        # Create or update directed relationship
        query = f"""
        MATCH (s {{id: $source_id}}), (t {{id: $target_id}})
        MERGE (s)-[r:{rel_type}]->(t)
        SET r.capacity = $capacity,
            r.flow = $flow,
            r.propagation_delay_minutes = $propagation_delay_minutes,
            r.redundancy_level = $redundancy_level,
            r.is_active = $is_active,
            r.source = $source,
            r.confidence = $confidence,
            r.status = $status,
            r.last_updated = $last_updated
        """
        self.execute_write(query, params)
        return True, "Relationship added successfully"

    def remove_relationship(self, source_id: str, rel_type: str, target_id: str) -> bool:
        """Removes a specific directed relationship."""
        query = f"""
        MATCH (s {{id: $source_id}})-[r:{rel_type}]->(t {{id: $target_id}})
        DELETE r
        """
        self.execute_write(query, {"source_id": source_id, "target_id": target_id})
        return True

    def get_all_relationships(self) -> List[Dict[str, Any]]:
        """Returns all directed relationships with properties and provenance."""
        query = """
        MATCH (s)-[r]->(t)
        RETURN s.id AS source_id, s.name AS source_name, s.type AS source_type,
               type(r) AS type,
               r.capacity AS capacity, r.flow AS flow,
               r.propagation_delay_minutes AS propagation_delay_minutes,
               r.redundancy_level AS redundancy_level,
               r.is_active AS is_active,
               r.source AS source,
               r.confidence AS confidence,
               r.status AS status,
               r.last_updated AS last_updated,
               t.id AS target_id, t.name AS target_name, t.type AS target_type
        """
        rows = self.execute_query(query)
        result = []
        infrastructure_types = {item.value for item in InfrastructureType}
        relationship_types = {item.value for item in RelationshipType}
        for r in rows:
            edge = dict(r)
            if (edge.get("source_type") in infrastructure_types
                    and edge.get("target_type") in infrastructure_types
                    and edge.get("type") in relationship_types):
                result.append(edge)
        return result

    # -------------------------------------------------------------
    # Graph Traversal & Inspection
    # -------------------------------------------------------------

    def get_neighbors(self, node_id: str) -> Dict[str, List[Dict[str, Any]]]:
        """Returns upstream suppliers, downstream dependents, and bidirectional neighbors."""
        upstream_q = """
        MATCH (s)-[r]->(t {id: $id})
        RETURN s.id AS id, s.name AS name, s.type AS type, s.status AS status, type(r) AS rel_type, r.capacity AS capacity, r.is_active AS is_active
        """
        downstream_q = """
        MATCH (s {id: $id})-[r]->(t)
        RETURN t.id AS id, t.name AS name, t.type AS type, t.status AS status, type(r) AS rel_type, r.capacity AS capacity, r.is_active AS is_active
        """
        upstream = self.execute_query(upstream_q, {"id": node_id})
        downstream = self.execute_query(downstream_q, {"id": node_id})
        return {
            "upstream_suppliers": upstream,
            "downstream_dependents": downstream
        }

    def node_count(self) -> int:
        """Returns infrastructure asset count, excluding agent provenance nodes."""
        return len(self.get_all_nodes())

    def relationship_count(self) -> int:
        """Returns infrastructure dependency count, excluding agent trace links."""
        valid_types = {item.value for item in RelationshipType}
        return sum(1 for rel in self.get_all_relationships() if rel.get("type") in valid_types)

    def reset_graph(self):
        """Clears all nodes and relationships."""
        self.execute_write("MATCH (n) DETACH DELETE n")

    def export_graph(self) -> Dict[str, Any]:
        """Serializes current graph to a JSON-compatible dict."""
        return {
            "version": "1.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "nodes": self.get_all_nodes(),
            "relationships": self.get_all_relationships()
        }

    def import_graph(self, data: Dict[str, Any]) -> Tuple[int, int]:
        """Loads nodes and relationships from a serialized dictionary."""
        nodes_loaded = 0
        rels_loaded = 0

        # Import nodes first
        for nd in data.get("nodes", []):
            try:
                # Clean up properties
                labels = nd.pop("labels", None)
                node_type = nd.get("type") or (labels[0] if labels else "PowerStation")
                node_model = NodeModel(
                    id=nd["id"],
                    name=nd["name"],
                    type=InfrastructureType(node_type),
                    status=OperationalStatus(nd.get("status", "OPERATIONAL")),
                    capacity=float(nd.get("capacity", 100.0)),
                    demand=float(nd.get("demand", 80.0)),
                    lat=float(nd.get("lat", -1.286389)),
                    lng=float(nd.get("lng", 36.817223)),
                    criticality=float(nd.get("criticality", 0.5)),
                    has_backup=bool(nd.get("has_backup", False)),
                    backup_duration_minutes=float(nd.get("backup_duration_minutes", 0.0)),
                    backup_fuel_level=float(nd.get("backup_fuel_level", 1.0)),
                    failure_propagation_delay_minutes=float(nd.get("failure_propagation_delay_minutes", 15.0)),
                    service_threshold=float(nd.get("service_threshold", 0.6)),
                    population_served=int(nd.get("population_served", 0)),
                    district=nd.get("district"),
                    source=nd.get("source", "seed_import"),
                    confidence=float(nd.get("confidence", 1.0)),
                    last_updated=nd.get("last_updated")
                )
                self.add_node(node_model)
                nodes_loaded += 1
            except Exception as e:
                logger.error(f"Error importing node {nd}: {e}")

        # Import relationships
        for rd in data.get("relationships", []):
            try:
                rel_model = RelationshipModel(
                    source_id=rd["source_id"],
                    target_id=rd["target_id"],
                    type=RelationshipType(rd["type"]),
                    capacity=float(rd.get("capacity", 100.0)),
                    flow=float(rd.get("flow", 80.0)),
                    propagation_delay_minutes=float(rd.get("propagation_delay_minutes", 0.0)),
                    redundancy_level=int(rd.get("redundancy_level", 1)),
                    is_active=bool(rd.get("is_active", True)),
                    source=rd.get("source", "seed_import"),
                    confidence=float(rd.get("confidence", 1.0)),
                    status=rd.get("status", "ACCEPTED"),
                    last_updated=rd.get("last_updated")
                )
                ok, msg = self.add_relationship(rel_model, validate_domain=False)
                if ok:
                    rels_loaded += 1
                else:
                    logger.warning(f"Skipping invalid relationship: {msg}")
            except Exception as e:
                logger.error(f"Error importing relationship {rd}: {e}")

        return nodes_loaded, rels_loaded
