# RippleCity HTTP API

The FastAPI application is `backend.api:app`. Run it from the repository root with:

```cmd
.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

The graph database path comes from `RELATE_DB_PATH` and defaults to `./data/ripplecity.relate`. The application opens the persistent Relate store during startup and closes it during shutdown. Interactive OpenAPI documentation is available at `/docs`.

## Routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Process health check |
| GET | `/api/v1/graph/summary` | Node and relationship counts |
| GET | `/api/v1/graph/nodes` | List nodes; optional `type` and `status` filters |
| GET | `/api/v1/graph/nodes/{node_id}` | Read one node |
| GET | `/api/v1/graph/nodes/{node_id}/neighbors` | Read upstream suppliers and downstream dependents |
| GET | `/api/v1/graph/relationships` | List relationships; optional `type` filter |
| GET | `/api/v1/investigations?limit=20` | List recent persisted agent investigations |
| GET | `/api/v1/investigations/{investigation_id}` | Inspect ordered evidence, simulation metrics, and recovery evaluations |
| POST | `/api/v1/graph/nodes` | Create or update a typed node |
| POST | `/api/v1/graph/relationships` | Create a validated directed relationship |
| PATCH | `/api/v1/graph/nodes/{node_id}/status?status=FAILED` | Update an existing node status |
| PATCH | `/api/v1/graph/nodes/{node_id}/capacity?capacity=100` | Update an infrastructure node capacity |
| POST | `/api/v1/graph/ingest` | Ingest a JSON graph object with `nodes` and `relationships` arrays |
| POST | `/api/v1/simulations` | Run a deterministic simulation against the stored graph |
| POST | `/api/v1/simulations/what-if` | Create an immutable graph-version branch manifest and simulate the changed copy without rewriting base infrastructure |
| POST | `/api/v1/simulations/delay-analysis` | Compare no action with the same intervention at sampled times; returns population-minutes, critical outage-minutes and safe-time resolution |
| GET | `/api/v1/simulations/runs?limit=20` | List persisted deterministic run records |
| GET | `/api/v1/simulations/runs/{run_id}` | Retrieve a persisted run's event history and final summary |
| POST | `/api/v1/recovery-plans/compare?node_id=SUB-04` | Compare planner strategies through simulation |
| POST | `/api/v1/recovery-plans/trial` | Run one named recovery strategy and return its independently computed timeline, evaluation, and actions |
| POST | `/api/v1/recovery-plans/verify` | Independently check a candidate plan, simulate accepted plans, and persist the decision and outcome to Relate |
| GET | `/api/v1/recovery-plans/verifications/{verification_id}` | Retrieve the persisted candidate, actions, verification decision, linked run, and outcome events |
| POST | `/api/v1/investigations` | Trace an explicit asset ID through graph and simulation evidence |

Simulation payloads accept `name`, `description`, `duration_hours`, `time_step_minutes`, a non-empty `initial_failures` array (`node_id`, optional `fail_at_minute`, optional `duration_minutes`), and optional `interventions` (`node_id`, `action`, optional `apply_at_minute`, `params`). Unknown node IDs are rejected before the engine runs. Pydantic validation errors return HTTP 422, and reads of missing nodes return HTTP 404.

## Example

```json
{
  "name": "Westport substation outage",
  "duration_hours": 6,
  "time_step_minutes": 15,
  "initial_failures": [{"node_id": "SUB-04", "fail_at_minute": 0}]
}
```

Investigation payloads accept `query` (with an explicit asset ID) and optional `duration_hours`. The report is synthesized from the graph traversal, simulation events, and planner scores; ambiguous or missing asset references are rejected rather than defaulting to a demo asset.

Recovery trial payload: `{"node_id":"SUB-04","strategy_type":"GRAPH_AWARE","duration_hours":6}`. Supported strategies are `GRAPH_AWARE`, `RAPID_SWITCH`, `GREEDY_BASELINE`, and `DO_NOTHING`. Each trial begins from the same failed-asset scenario and returns the resulting timeline alongside cost, risk hours, stabilization time, feasibility, and modeled actions. Submit a complete `RecoveryPlan` with `failed_node_id` to `/api/v1/recovery-plans/verify`. Accepted plans are independently simulated; rejected plans return violations without an outcome run. Both decisions are persisted and retrievable by `verification_id`. `SWITCH_TIE_LINE` requires an active `CONNECTED_TO` edge to an operational substation; transferred power is bounded by edge capacity relative to target demand.

Delay analysis payload example: `{"failed_node_id":"SUB-04","action_node_id":"WP-03","action":"ACTIVATE_BACKUP_FUEL","intervention_minutes":[0,15,30,60],"duration_hours":6,"time_step_minutes":15}`. Population-minutes are integrated from unique population-served values in each fixed-step snapshot (the dataset has no resident-level identity model), so this is a model metric rather than a census estimate. Safe intervention time is only the latest tested sample and is bounded by the simulation resolution.

Simulation POST responses include `run_record_id`; edited what-if runs also return `branch_id`, `parent_graph_version`, and `graph_version`. Branch changes are kept separate from the base graph and persisted as a Relate branch manifest.

Each POST investigation response includes `investigation_id`. Its trace is persisted in Relate under `AgentInvestigation`, `AgentEvidence`, `AgentSimulation`, and `AgentPlanEvaluation` labels and linked to the target infrastructure asset. These records are excluded from infrastructure lists, counts, and simulation inputs.
