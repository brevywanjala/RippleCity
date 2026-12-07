# Investigator, Planner, and Verifier contracts

These are deterministic application roles over Relate and the simulator. No role receives unrestricted database or infrastructure control. No external LLM is connected in the current build.

## Investigator

**Inputs:** a question containing an explicit infrastructure asset ID and a simulation horizon.

**Reads:** typed infrastructure nodes and relationships from Relate; neighbors and provenance; a deterministic forecast; planner evaluations.

**Output:** target asset, plain-language explanation, cascade consequences, critical facilities, comparative plan metrics, and an ordered evidence chain. The result is persisted as an investigation subgraph and returned with an `investigation_id`. Claims are grounded in graph/event values or labeled as synthetic model assumptions.

## Planner

**Inputs:** failed asset, graph nodes/relationships, modeled constraints, and horizon.

**Output:** named candidate plans with action descriptions, target assets, costs, resource capacity, feasibility violations, metrics, and a simulated timeline. Current strategies are deterministic heuristics rather than an optimization solver.

## Verifier

**Inputs:** a typed `RecoveryPlan`, failed asset, graph snapshot, and horizon.

**Checks:** action targets exist, budget and crew limits are respected, and a mobile generator has enough declared capacity for the graph target's demand. Rejected proposals return machine-readable violations and no successful simulation. Accepted proposals are independently run through the deterministic engine.

## Provenance

Simulation runs and branch manifests are append-only Relate records. Runs include the event history, summary, graph version, scenario ID, timestep, and horizon. Branch manifests carry parent and child graph hashes and edited properties. Verification records persist candidate plans, actions, decision, and outcomes in Relate and can be retrieved through `/api/v1/recovery-plans/verifications/{id}`. The guided demo reads back these records and offers an evidence download. Infrastructure reads exclude agent-context relationships, so recording an investigation does not change the infrastructure graph version.
