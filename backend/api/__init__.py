"""FastAPI application exposing RippleCity's graph and deterministic workflows."""

from contextlib import asynccontextmanager
import copy
import os
import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from backend.graph.client import RelateGraphClient
from backend.graph.schema import NodeModel, OperationalStatus, RelationshipModel, InfrastructureType
from backend.ingestion.pipeline import IngestionPipeline
from backend.planning.recovery_planner import RecoveryPlanner, RecoveryPlan
from backend.verification.verifier import RecoveryVerifier
from backend.simulation.engine import SimulationEngine, SimulationScenario
from backend.agents.investigator import IncidentInvestigator


class FailureRequest(BaseModel):
    node_id: str
    fail_at_minute: float = Field(default=0.0, ge=0.0)
    duration_minutes: Optional[float] = Field(default=None, ge=0.0)


class InterventionRequest(BaseModel):
    node_id: str
    action: str
    apply_at_minute: float = Field(default=0.0, ge=0.0)
    params: Dict[str, Any] = Field(default_factory=dict)


class SimulationRequest(BaseModel):
    name: str = "Infrastructure Incident"
    description: str = ""
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)
    time_step_minutes: float = Field(default=15.0, gt=0.0, le=1440.0)
    initial_failures: List[FailureRequest] = Field(min_length=1)
    interventions: List[InterventionRequest] = Field(default_factory=list)

    @field_validator("time_step_minutes")
    @classmethod
    def validate_time_step(cls, value: float) -> float:
        if value != int(value):
            raise ValueError("time_step_minutes must be a whole number")
        return value


class IngestRequest(BaseModel):
    data: Dict[str, Any]


class WhatIfRequest(BaseModel):
    initial_failures: List[FailureRequest] = Field(min_length=1)
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)
    time_step_minutes: float = Field(default=15.0, gt=0.0, le=1440.0)
    relationship_changes: List[Dict[str, Any]] = Field(default_factory=list)
    node_changes: List[Dict[str, Any]] = Field(default_factory=list)

    @field_validator("time_step_minutes")
    @classmethod
    def validate_time_step(cls, value: float) -> float:
        if value <= 0 or value != int(value):
            raise ValueError("time_step_minutes must be a positive whole number")
        return value


class RecoveryTrialRequest(BaseModel):
    node_id: str
    strategy_type: str
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)


class DelayAnalysisRequest(BaseModel):
    failed_node_id: str
    action_node_id: str
    action: str = "ACTIVATE_BACKUP_FUEL"
    intervention_minutes: List[float] = Field(default_factory=lambda: [0, 15, 30, 60, 90, 105])
    refuel_minutes: float = Field(default=180.0, ge=0.0)
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)
    time_step_minutes: float = Field(default=15.0, gt=0.0, le=60.0)

    @field_validator("time_step_minutes")
    @classmethod
    def validate_time_step(cls, value: float) -> float:
        if value <= 0 or value != int(value):
            raise ValueError("time_step_minutes must be a positive whole number")
        return value


class VerifyPlanRequest(BaseModel):
    failed_node_id: str
    plan: RecoveryPlan
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = RelateGraphClient(db_path=os.getenv("RELATE_DB_PATH", "./data/ripplecity.relate"))
    client.init_schema()
    app.state.graph = client
    yield
    client.close()


app = FastAPI(title="RippleCity API", version="0.1.0", lifespan=lifespan)


def graph() -> RelateGraphClient:
    client = getattr(app.state, "graph", None)
    if client is None:
        raise HTTPException(status_code=503, detail="Graph store is not initialized")
    return client


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/graph/summary")
async def graph_summary() -> Dict[str, int]:
    client = graph()
    return {"node_count": client.node_count(), "relationship_count": client.relationship_count()}


@app.get("/api/v1/graph/nodes")
async def list_nodes(type: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
    nodes = graph().get_all_nodes()
    return [n for n in nodes if (type is None or n.get("type") == type) and (status is None or n.get("status") == status)]


@app.get("/api/v1/graph/nodes/{node_id}")
async def get_node(node_id: str) -> Dict[str, Any]:
    node = graph().get_node(node_id)
    if node is None:
        raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found")
    return node


@app.get("/api/v1/graph/nodes/{node_id}/neighbors")
async def get_neighbors(node_id: str) -> Dict[str, Any]:
    client = graph()
    if client.get_node(node_id) is None:
        raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found")
    return client.get_neighbors(node_id)


@app.get("/api/v1/graph/relationships")
async def list_relationships(type: Optional[str] = None) -> List[Dict[str, Any]]:
    rels = graph().get_all_relationships()
    return [r for r in rels if type is None or r.get("type") == type]


@app.post("/api/v1/graph/nodes", status_code=201)
async def create_node(node: NodeModel) -> Dict[str, Any]:
    graph().add_node(node)
    return graph().get_node(node.id) or node.model_dump(mode="json")


@app.post("/api/v1/graph/relationships", status_code=201)
async def create_relationship(rel: RelationshipModel) -> Dict[str, str]:
    success, message = graph().add_relationship(rel)
    if not success:
        raise HTTPException(status_code=422, detail=message)
    return {"status": "created", "message": message}


@app.patch("/api/v1/graph/nodes/{node_id}/status")
async def set_node_status(node_id: str, status: OperationalStatus = Query(...)) -> Dict[str, Any]:
    client = graph()
    if client.get_node(node_id) is None:
        raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found")
    client.update_node_status(node_id, status)
    return client.get_node(node_id) or {"id": node_id, "status": status.value}


@app.patch("/api/v1/graph/nodes/{node_id}/capacity")
async def set_node_capacity(node_id: str, capacity: float = Query(..., ge=0.0)) -> Dict[str, Any]:
    client = graph()
    node = client.get_node(node_id)
    if node is None or node.get("type") not in {value.value for value in InfrastructureType}:
        raise HTTPException(status_code=404, detail=f"Infrastructure node '{node_id}' not found")
    client.set_node_capacity(node_id, capacity)
    return client.get_node(node_id) or {"id": node_id, "capacity": capacity}


@app.post("/api/v1/graph/ingest")
async def ingest_graph(request: IngestRequest) -> Dict[str, Any]:
    try:
        _, _, report = IngestionPipeline(graph()).ingest_json(json.dumps(request.data))
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return report.to_dict()


class InvestigationRequest(BaseModel):
    query: str = Field(min_length=1)
    duration_hours: float = Field(default=6.0, gt=0.0, le=168.0)


@app.post("/api/v1/investigations")
async def investigate(request: InvestigationRequest) -> Dict[str, Any]:
    try:
        return IncidentInvestigator(graph()).investigate(request.query, request.duration_hours).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/investigations")
async def list_investigations(limit: int = Query(default=20, ge=1, le=100)) -> List[Dict[str, Any]]:
    return graph().list_investigations(int(limit))


@app.get("/api/v1/investigations/{investigation_id}")
async def get_investigation(investigation_id: str) -> Dict[str, Any]:
    result = graph().get_investigation(investigation_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return result


@app.post("/api/v1/simulations")
async def run_simulation(request: SimulationRequest) -> Dict[str, Any]:
    client = graph()
    known = {n["id"] for n in client.get_all_nodes()}
    requested_ids = [f.node_id for f in request.initial_failures] + [i.node_id for i in request.interventions]
    missing = sorted(set(requested_ids) - known)
    if missing:
        raise HTTPException(status_code=422, detail=f"Unknown graph node(s): {', '.join(missing)}")
    scenario = SimulationScenario(
        name=request.name,
        description=request.description,
        duration_hours=request.duration_hours,
        time_step_minutes=request.time_step_minutes,
        initial_failures=[f.model_dump(exclude_none=True) for f in request.initial_failures],
        interventions=[i.model_dump() for i in request.interventions],
    )
    result = SimulationEngine(client.get_all_nodes(), client.get_all_relationships()).run(scenario)
    result["run_record_id"] = client.record_simulation_run(result)
    return result


@app.post("/api/v1/simulations/what-if")
async def run_what_if(request: WhatIfRequest) -> Dict[str, Any]:
    client = graph()
    try:
        base_nodes = client.get_all_nodes()
        base_relationships = client.get_all_relationships()
        known_nodes = {node["id"]: node for node in base_nodes}
        known_relationships = base_relationships
        relationship_validations = []
        for change in request.relationship_changes:
            source_id, target_id, rel_type = change["source_id"], change["target_id"], change["type"]
            if source_id not in known_nodes or target_id not in known_nodes:
                raise ValueError("Relationship endpoints must be existing infrastructure assets")
            if rel_type not in {"POWERS", "SUPPLIES_WATER_TO", "CONNECTED_TO", "HAS_BACKUP"}:
                raise ValueError("What If mode supports power, water, connection, and backup relationships")
            active = bool(change["is_active"])
            if active:
                model = RelationshipModel.model_validate({**change, "source": "what_if_user"})
                from backend.graph.schema import validate_relationship_integrity
                valid, reason = validate_relationship_integrity(
                    InfrastructureType(known_nodes[source_id]["type"]), model.type,
                    InfrastructureType(known_nodes[target_id]["type"]),
                )
                if not valid:
                    raise ValueError(reason)
                relationship_validations.append((change, model))
            else:
                if not any(r["source_id"] == source_id and r["target_id"] == target_id and r["type"] == rel_type for r in known_relationships):
                    raise ValueError("Relationship to disconnect was not found")
                relationship_validations.append((change, None))
        for change in request.node_changes:
            if change["node_id"] not in known_nodes:
                raise ValueError(f"Unknown infrastructure node '{change['node_id']}'")
            if float(change["capacity"]) < 0:
                raise ValueError("Capacity must be non-negative")
        known = set(known_nodes)
        missing = sorted({failure.node_id for failure in request.initial_failures} - known)
        if missing:
            raise ValueError(f"Unknown graph node(s): {', '.join(missing)}")
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    branch_nodes = copy.deepcopy(base_nodes)
    branch_relationships = copy.deepcopy(base_relationships)
    for change, model in relationship_validations:
        existing = next((rel for rel in branch_relationships if rel["source_id"] == change["source_id"]
                         and rel["target_id"] == change["target_id"] and rel["type"] == change["type"]), None)
        if existing:
            existing["is_active"] = bool(change["is_active"])
            existing["source"] = "what_if_branch"
        elif model:
            branch_relationships.append(model.model_dump(mode="json"))
    for change in request.node_changes:
        next(node for node in branch_nodes if node["id"] == change["node_id"])["capacity"] = float(change["capacity"])
    parent_graph_version = SimulationEngine.graph_version_for(base_nodes, base_relationships)
    scenario = SimulationScenario(
        name="What If: Changed Infrastructure Network",
        duration_hours=request.duration_hours,
        time_step_minutes=request.time_step_minutes,
        initial_failures=[failure.model_dump(exclude_none=True) for failure in request.initial_failures],
    )
    result = SimulationEngine(branch_nodes, branch_relationships).run(scenario)
    result["graph_changes"] = {"relationships": request.relationship_changes, "nodes": request.node_changes}
    result["parent_graph_version"] = parent_graph_version
    result["branch_id"] = client.record_scenario_branch(
        parent_graph_version, result["graph_version"], result["scenario_id"], result["graph_changes"]
    )
    result["run_record_id"] = client.record_simulation_run(result, result["branch_id"])
    return result


@app.get("/api/v1/simulations/runs/{run_id}")
async def get_simulation_run(run_id: str) -> Dict[str, Any]:
    result = graph().get_simulation_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Simulation run not found")
    return result


@app.get("/api/v1/simulations/runs")
async def list_simulation_runs(limit: int = Query(default=20, ge=1, le=100)) -> List[Dict[str, Any]]:
    return graph().list_simulation_runs(limit)


@app.post("/api/v1/simulations/delay-analysis")
async def analyze_intervention_delay(request: DelayAnalysisRequest) -> Dict[str, Any]:
    client = graph()
    nodes = client.get_all_nodes()
    known = {node["id"] for node in nodes}
    missing = sorted({request.failed_node_id, request.action_node_id} - known)
    if missing:
        raise HTTPException(status_code=422, detail=f"Unknown infrastructure node(s): {', '.join(missing)}")
    if request.action not in {"ACTIVATE_BACKUP_FUEL", "REROUTE_WATER", "SWITCH_TIE_LINE"}:
        raise HTTPException(status_code=422, detail="Unsupported delay-analysis action")
    if any(t < 0 or t > request.duration_hours * 60 for t in request.intervention_minutes):
        raise HTTPException(status_code=422, detail="Intervention time must fall within the scenario horizon")
    engine = SimulationEngine(nodes, client.get_all_relationships())
    runs = [{"label": "No intervention", "apply_at_minute": None}]
    runs.extend({"label": f"Intervene at {minute:g} minutes", "apply_at_minute": minute}
                for minute in sorted(set(request.intervention_minutes)))
    output = []
    for run in runs:
        interventions = [] if run["apply_at_minute"] is None else [{
            "node_id": request.action_node_id, "action": request.action,
            "apply_at_minute": run["apply_at_minute"],
            "params": {"refuel_minutes": request.refuel_minutes},
        }]
        result = engine.run(SimulationScenario(
            name=f"Delay analysis: {run['label']}", duration_hours=request.duration_hours,
            time_step_minutes=request.time_step_minutes,
            initial_failures=[{"node_id": request.failed_node_id, "fail_at_minute": 0}],
            interventions=interventions,
        ))
        ticks = result["timeline_ticks"]
        peak_population = max((tick["summary"]["total_population_affected"] for tick in ticks), default=0)
        intervals = ticks[:-1]
        pop_minutes = sum(tick["summary"]["total_population_affected"] * request.time_step_minutes for tick in intervals)
        critical_node_ids = {node["id"] for node in nodes if node.get("type") in {"Hospital", "EmergencyFacility"}}
        critical_minutes = sum(
            sum(1 for node_id in critical_node_ids
                if tick.get("node_states", {}).get(node_id, {}).get("status") in {"AT_RISK", "FAILED", "DEGRADED"})
            * request.time_step_minutes
            for tick in intervals
        )
        critical_event = next((event for event in result["events"]
                               if event["new_status"] == "FAILED"
                               and event["node_type"] in {"Hospital", "EmergencyFacility"}), None)
        threshold_event = next((event for event in result["events"]
                                if event["new_status"] in {"AT_RISK", "FAILED"}
                                and event["node_type"] in {"Hospital", "EmergencyFacility"}), None)
        output.append({
            "label": run["label"], "apply_at_minute": run["apply_at_minute"],
            "peak_affected_population": peak_population,
            "population_minutes_disrupted": pop_minutes,
            "critical_facility_outage_minutes": critical_minutes,
            "time_to_service_restoration_minutes": next((
                tick["minute"] for tick in ticks
                if tick["minute"] > 0 and tick["summary"]["total_population_affected"] == 0
            ), None),
            "time_to_first_critical_failure_minutes": critical_event["time_minutes"] if critical_event else None,
            "time_to_first_critical_threshold_minutes": threshold_event["time_minutes"] if threshold_event else None,
            "intervention_safe_through_sampled_time": threshold_event is None,
            "events_count": result["events_count"], "final_summary": result["final_summary"],
            "simulation": result,
        })
    sampled_safe = [run["apply_at_minute"] for run in output if run["apply_at_minute"] is not None and run["intervention_safe_through_sampled_time"]]
    baseline_metrics = next((run for run in output if run["apply_at_minute"] is None), None)
    baseline_population_minutes = baseline_metrics["population_minutes_disrupted"] if baseline_metrics else 0
    for run in output:
        run["improvement_vs_no_action_pct"] = (
            round((baseline_population_minutes-run["population_minutes_disrupted"])/baseline_population_minutes*100, 1)
            if baseline_population_minutes > 0 else 0.0
        )
    return {"failed_node_id": request.failed_node_id, "action_node_id": request.action_node_id,
            "action": request.action, "time_resolution_minutes": request.time_step_minutes,
            "latest_safe_sampled_intervention_minute": max(sampled_safe) if sampled_safe else None,
            "safe_time_note": "Latest safe sampled time only; resolution is limited to the configured simulation step.",
            "runs": output}


@app.post("/api/v1/recovery-plans/compare")
async def compare_recovery_plans(
    node_id: str = Query(...),
    duration_hours: float = Query(default=6.0, gt=0.0, le=168.0),
) -> List[Dict[str, Any]]:
    client = graph()
    if client.get_node(node_id) is None:
        raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found")
    planner = RecoveryPlanner(client.get_all_nodes(), client.get_all_relationships())
    return [evaluation.model_dump() for evaluation in planner.compare_all_strategies(node_id, duration_hours)]


@app.post("/api/v1/recovery-plans/trial")
async def trial_recovery_plan(request: RecoveryTrialRequest) -> Dict[str, Any]:
    client = graph()
    if client.get_node(request.node_id) is None:
        raise HTTPException(status_code=404, detail=f"Node '{request.node_id}' not found")
    planner = RecoveryPlanner(client.get_all_nodes(), client.get_all_relationships())
    try:
        evaluation, simulation, actions = planner.run_named_plan(
            request.node_id, request.strategy_type, request.duration_hours
        )
        evaluations = planner.compare_all_strategies(request.node_id, request.duration_hours)
        baseline = next((item for item in evaluations if item.strategy_type == "DO_NOTHING"), None)
        if baseline and baseline.composite_resilience_score > 0:
            evaluation.relative_improvement_pct = round(max(0.0, (baseline.composite_resilience_score-evaluation.composite_resilience_score)/baseline.composite_resilience_score*100), 1)
        simulation["run_record_id"] = client.record_simulation_run(simulation)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"evaluation": evaluation.model_dump(), "simulation": simulation, "actions": actions}


@app.post("/api/v1/recovery-plans/verify")
async def verify_recovery_plan(request: VerifyPlanRequest) -> Dict[str, Any]:
    client = graph()
    nodes = client.get_all_nodes()
    relationships = client.get_all_relationships()
    result = RecoveryVerifier(nodes, relationships).verify(
        request.plan, request.failed_node_id, request.duration_hours
    )
    result["graph_version"] = SimulationEngine.graph_version_for(nodes, relationships)
    run_id = None
    if result.get("simulation") is not None:
        run_id = client.record_simulation_run(result["simulation"])
        result["simulation"]["run_record_id"] = run_id
    result["verification_id"] = client.record_verification(
        request.failed_node_id, request.plan.model_dump(mode="json"), result,
        result["graph_version"], run_id,
    )
    return result


@app.get("/api/v1/recovery-plans/verifications/{verification_id}")
async def get_recovery_verification(verification_id: str) -> Dict[str, Any]:
    result = graph().get_verification(verification_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Recovery verification not found")
    return result
