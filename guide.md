# RIPPLECITY — AUTONOMOUS BUILD & VALIDATION DIRECTIVE

## Project Status & Progress Tracking
*Authoritative Implementation and Acceptance Guide*

### Current Implementation Phase
- **Phase 8: Local demo readiness** (in progress; cinematic temporal demo improved; external contest publication tasks remain)
- **Phase 7 extension: Persistent agent context graph** (COMPLETE; Relate-backed investigation provenance is inspectable)

### Completed Features
- Graph schema, synthetic city generation, multi-format ingestion, persistent Relate client, deterministic simulation, recovery planning, and grounded-tool investigator modules are present.
- FastAPI endpoints connect graph inspection and mutation, JSON ingestion, deterministic simulation, and recovery strategy comparison to the persistent graph store.
- React/TypeScript dashboard implemented with live graph topology, node inspector, simulation timeline, recovery comparison, and evidence-backed investigator report.
- Investigator alias handling, missing-target errors, and report claims now use graph and simulation results; `/api/v1/investigations` exposes the workflow.
- Each investigation now persists as a separate agent-context subgraph in the same Relate store: investigation, linked asset, ordered evidence records, simulation metrics, evaluated plans, and recommended plan. Dedicated list/detail APIs expose the records; infrastructure readers filter these labels out of simulations and city-map counts.
- Reproducible local setup, seed scripts, and project overview documented in `README.md`.
- API reference added at `docs/api.md`.
- Relate API thread-affinity defect fixed by keeping graph-backed FastAPI handlers on the connection's event-loop thread.
- CMD first-run setup now uses the published `relate-db==1.0.0` distribution.
- Scale and connected-context ablations are reproducible with `python -m scripts.run_validation`; report: `docs/validation-report.md`.
- Hackathon and Relate research documented in `docs/hackathon-readiness.md`; published rules were checked and unresolved draft placeholders are explicitly recorded.
- Network topology map coordinates and sidebar section navigation fixed.
- TypeScript strict typecheck, Vite production build, and live dev proxy verified.
- Generated runtime artifacts are excluded by `.gitignore`.

### Remaining Features
- Phase 5: Configurable LLM synthesis remains unimplemented; deterministic grounded report is the supported mode.
- Phase 6: The browser dashboard uses a schematic graph view with Relate-backed asset status editing; geographic tile maps and relationship editing in the UI are not included. Full graph edits are available via API.
- Phase 7: Unit and API-thread regression tests, graph-vs-flat and mutation ablations, planner comparison, and isolated-node scale measurements through 10k are complete. Dense 10k-edge topology and multi-seed statistical studies remain future validation.
- Phase 8: README, API guide, benchmark report, hackathon checklist, timed demo runbook, seed/bootstrap commands, and clean artifact ignores are complete. Public GitHub publication and original demo recording must be completed by the project owner.
- The investigator dashboard displays the stored provenance chain and retrieves the persisted Relate detail record.
- Judge-facing simulation flow now presents a six-stage failure story, click-through timeline events, an asset impact explanation with direct Relate relationship evidence, and What If graph mutations followed by a fresh scenario run and baseline comparison.
- Simulation now opens a translucent reporter-style side panel with city introduction, named service pathways, failure trigger, plain-language consequence narration, autoplay/scrubbing, affected assets, and iterative recovery trials. The recovery-trial API returns the actual intervention timeline and model evaluation for each plan.
- Reporter playback now follows configured timestep and offers play/pause, 1×/5×/20×, previous/next beat, replay, 10:00 simulation labels, computed intervention-delay comparisons, and event rule/ID/evidence details.
- Delay API now reports per-step population-minutes, critical-facility outage-minutes, sampled safe threshold timing, time-to-restoration, and improvement versus the same no-action run. Population overlap is not represented in the synthetic data and is documented as a metric limitation.
- What-if graph edits create immutable branch manifests and simulation runs in Relate while preserving the base graph; API and UI language now describe this accurately. Persisted run list/detail routes are available.
- Added `docs/temporal-simulation.md`, `docs/cinematic-storyboard.md`, and `docs/agent-contracts.md`; API docs and README now describe the actual behavior and limitations.
- The overview opens on normal operations; a baseline one-hour run keeps all 153 seeded infrastructure assets operational across all snapshots. The map uses a custom schematic of fictional Rippleford, with locally drawn streets, districts, parks, waterway, zoomable assets, and healthy/degraded/failed/offline relationship colors; it does not load real-world tiles.
- The engine now treats a missing last power supplier as loss of power for pumps/treatment plants and a missing last water supplier as reserve depletion for hospitals. This prevents disconnected utility edges from being treated as full service.
- Added a reproducible nine-case normal-day/outage/connection/backup/intervention matrix in `datasets/scenarios/city_resilience_matrix.json`; run it with `python -m scripts.run_city_scenario_matrix`. Full measured results are in `docs/city-scenario-report.md` and `datasets/benchmarks/city-scenario-results.json`.

### Architectural Decisions
- Architecture: Decoupled FastAPI backend + React Vite TypeScript frontend.
- Relate integration: Inspect official Relate DB (`relatedb/relate` and Neo4j Relate) capabilities, protocols, and file persistence formats.
- Simulation: Pure deterministic event/tick-based engine independent of LLMs to guarantee reproducibility and speed.
- AI layer: Deterministic graph/simulation/planner tools and evidence-grounded synthesis; no external LLM provider is connected.

### Test Results
- Investigator acceptance tests: 2 passed after grounding and alias fixes.
- Agent-context API coverage verifies persisted evidence, simulation summary, plan recommendation, and infrastructure-count isolation.
- What If API test verifies an existing power dependency can be disconnected in Relate and the simulator returns a new result using that changed graph.
- Backend: focused provenance API test passed; full suite had 12 passing before provenance. Later full-suite reruns were interrupted by execution timeouts in this environment.
- Strict TypeScript check: passed (`npm run typecheck`) after provenance UI changes.
- Latest TypeScript strict check: passed (`npm.cmd run typecheck` from `frontend`).
- Focused engine/planner/API/Relate persistence tests: 10 passed. Ingestion tests: 3 passed. Investigator tests: 2 passed (26.81 sec).
- Full backend suite exceeded the execution environment's ~30-second command window after partial progress; no failure was reported, but a complete suite result is not available.
- Isolated seeded API smoke: delay comparison returned 62.3%, 31.1%, and 10.4% lower modeled population-minutes at sampled +0/+30, +75, and +105 minute intervention times versus no action in a two-hour scenario. This single synthetic run is descriptive only.
- Existing port 8000 backend predates current changes and returned 404 for the new run-list route. Listener process inspection was denied by Windows; the existing Relate writer lock prevented a concurrent validation server from using the same database. Restart the existing backend in its own terminal to pick up code changes.
- Latest full backend suite: **22 passed in 40.81 seconds**, including the normal-day baseline and all seeded asset-failure coverage. Latest TypeScript typecheck passed; Vite root and transformed `App.tsx` returned HTTP 200. `vite build` remains blocked because esbuild cannot read `frontend/vite.config.ts` and the parent directory in this sandbox.
- Vite production build passed before provenance UI changes; a repeat was blocked when Windows denied esbuild access to the config path.
- Scale benchmark: median 1-hour simulation times were 6.25 ms (150 nodes), 32.38 ms (1k), 181.80 ms (5k), and 387.31 ms (10k) on Windows 11/Python 3.15.1; 1k+ cases use isolated filler nodes.
- Ablations: removing all relationships reduced scenario events from 17 to 1; removing the pivotal `SUB-04 -> WP-03` edge changed affected population from 160k to 50k model units. See `docs/validation-report.md` for scope limits.
- Live API smoke checks: health, graph summary (153 nodes/304 relationships), asset detail, 1-hour simulation (5 ticks/13 transitions), and grounded investigation passed.
- Vite dev browser entry and transformed dashboard module: HTTP 200; proxied graph summary returned HTTP 200.
- Vite production build passed before provenance UI changes; a repeat was blocked when Windows denied esbuild access to the config path.
- Vite dev server/browser entry: HTTP 200; proxied graph summary returned 200.

### Known Defects
- Full six-gate acceptance is not complete. The custom fictional street-style map carries synthetic assets, and the reporter supports event seeking/recentering, same-clock full-network branch maps, capacity-aware substation tie switching, and persisted verification/action/outcome records. Full-size interactive branch maps and a full graph-record browser remain incomplete. The repeatable headless browser E2E covers the main seeded flow; broad scenario coverage and explicit crew travel/resource contention remain incomplete. The fixed-step simulator defaults to 15-minute resolution.
- External submission remains incomplete until public repository publication and demo recording. Configurable LLM synthesis and a real tile map remain optional product extensions.

### Blockers
- Contest's published rules page still contains unresolved legal/editorial placeholders and conflicts with landing-page judging weights; confirm final terms before entry.

### Next Actions
1. Project owner: publish the source repository publicly and add the final requested repository topic.
2. Project owner: verify final eligibility/rules and record an original demonstration video (up to three minutes) using `docs/demo-script.md`.
3. Optional engineering work: add a configured LLM provider, geographic tiles, relationship editing in the UI, and denser/multi-seed scale studies.

---

## Your Role

You are the principal software architect, full-stack engineer, AI systems engineer, simulation engineer, and quality assurance lead responsible for building **RippleCity** from beginning to end.

Your assignment is to design, implement, test, benchmark, document, and deliver a fully working application suitable for submission to the **Relate by Neo4j Hackathon 2026**.

**Your first action is to create `guide.md` in the root of the repository and save this entire directive in it.** Use `guide.md` as the project's authoritative implementation and acceptance guide.

Do not simply create a project plan. Execute the plan, write the software, run the application, test its functionality, investigate failures, and fix them.

You have permission to make reasonable technical decisions independently. Do not repeatedly request approval for ordinary implementation details.

Do not claim that any feature, integration, test, or benchmark works unless you have executed and verified it.

---

# 1. Project Vision

**Project name:** RippleCity

**Tagline:** The AI that understands how cities break — and how to help them recover.

RippleCity is an AI-powered, graph-native infrastructure intelligence and resilience simulation platform.

Its purpose is to understand dependencies between critical city infrastructure, simulate cascading failures, identify vulnerable services, and discover effective recovery strategies.

The application must demonstrate that connected infrastructure information provides capabilities that cannot be reliably reproduced by a simple list of infrastructure assets.

### Primary capabilities

1. Construct an infrastructure knowledge graph from structured datasets and documents.
2. Persist infrastructure entities and relationships using Relate.
3. Allow users to inspect, query, edit, and validate graph relationships.
4. Simulate infrastructure failures and their cascading consequences.
5. Use an AI agent to investigate failures using graph evidence.
6. Generate feasible recovery strategies.
7. Independently evaluate and compare recovery strategies.
8. Visualize infrastructure status and changes through an interactive city interface.
9. Explain every conclusion using traceable graph evidence.
10. Benchmark the system against deterministic baselines.

The application must work end to end.

---

# 2. Hackathon Compliance

Before implementation, inspect the current official hackathon website, rules, and Relate documentation.

Official resources:

- https://relate.devpost.com/
- https://relate.devpost.com/rules
- https://github.com/relatedb/relate
- https://github.com/jexp/relate-ideas

Verify the current rules, eligibility, submission deadline, required deliverables, and judging criteria.

Do not assume that previously reported rules are accurate if the official pages have changed.

Make Relate a core architectural dependency, not a decorative integration.

Use the actual supported Relate APIs, persistence model, and query capabilities documented by the project. Do not invent SDK methods or silently substitute another database.

If a requested feature is unsupported by Relate, document the limitation and implement a clearly identified compatible alternative without misrepresenting it as native functionality.

Keep all new project work compliant with the competition's originality requirements.

---

# 3. Technology Architecture

Use the following preferred stack unless testing reveals a compelling technical reason to change it.

### Frontend

- React with TypeScript
- Vite
- Tailwind CSS
- React Flow or Cytoscape.js for graph visualization
- MapLibre GL JS for city maps
- Three.js only where it provides meaningful visualization benefits

### Backend

- Python
- FastAPI
- Pydantic
- Async task execution where appropriate
- Deterministic simulation engine
- Modular AI agent architecture

### Graph storage

- Relate as the primary persistent infrastructure graph store
- Cypher where supported
- Versioned graph schema and migration scripts
- Persistent incident and simulation records

### AI layer

Use a configurable LLM provider through environment variables.

The system must remain functional without an LLM for graph inspection, deterministic simulations, and baseline recovery planning.

The LLM is responsible for interpreting questions, selecting tools, investigating evidence, and explaining results.

It must not invent infrastructure dependencies or numerical simulation outcomes.

### Deployment

Support local development first.

Provide reproducible startup scripts and a deployment configuration suitable for a public demonstration.

Avoid unnecessary paid infrastructure.

---

# 4. Infrastructure Knowledge Graph

Design a typed graph representing a synthetic city.

### Node types

At minimum, support:

- Power stations
- Electrical substations
- Transformers
- Water treatment facilities
- Water pumps
- Water reservoirs
- Hospitals
- Emergency facilities
- Telecommunications facilities
- Traffic junctions
- Roads
- Residential districts
- Industrial facilities
- Backup generators

### Relationship types

Examples include:

- POWERS
- SUPPLIES_WATER_TO
- CONNECTED_TO
- DEPENDS_ON
- SERVES
- HAS_BACKUP
- TRANSPORTS_TO
- LOCATED_IN
- PROVIDES_SERVICE_TO

Each relationship must have a clear, documented meaning and direction.

### Properties

Support appropriate properties such as:

- Unique identifier
- Infrastructure type
- Operational status
- Capacity
- Demand
- Geographic coordinates
- Criticality
- Backup availability
- Backup duration
- Failure propagation delay
- Relationship source
- Confidence or verification status
- Last updated timestamp

Use explicit units for all numerical values.

### Graph integrity

Implement schema validation, identifier uniqueness, referential integrity, valid relationship types, and domain constraints.

Prevent invalid or duplicate infrastructure connections.

Every trusted relationship must be traceable to a source, a verified import, or an authorized user action.

---

# 5. Automatic Graph Construction

Build a graph ingestion pipeline capable of accepting:

- CSV
- JSON
- Structured infrastructure records
- Text-based infrastructure reports

Support optional PDF ingestion if time permits.

The pipeline must:

1. Parse input data.
2. Identify infrastructure entities.
3. Normalize names and identifiers.
4. Extract explicit relationships.
5. Propose inferred relationships separately.
6. Detect duplicates and conflicting information.
7. Validate relationship types and properties.
8. Present uncertain relationships for review.
9. Persist accepted relationships in Relate.
10. Generate an ingestion report.

Do not automatically promote uncertain LLM-generated relationships into the trusted graph.

Provide synthetic source documents and corresponding ground-truth relationships for evaluation.

Measure extraction precision, recall, and F1 score.

---

# 6. Persistent and Inspectable Relate Store

Persistence is a mandatory acceptance requirement.

The application must preserve graph records across process restarts.

Create a Graph Inspector interface where users can:

- View nodes and relationships.
- Search infrastructure entities.
- Inspect properties.
- Examine relationship provenance.
- Run supported graph queries.
- Add and modify authorized relationships.
- Review pending inferred relationships.

Provide reproducible instructions for inspecting the underlying Relate store independently of the frontend.

### Required persistence test

1. Start the application.
2. Insert a new hospital node.
3. Connect the hospital to a water pump.
4. Confirm the relationship exists.
5. Stop the application completely.
6. Restart using the existing persisted store.
7. Query the graph again.
8. Confirm that both the node and relationship survived.

Automate this test.

Also verify that a fresh installation can recreate the demonstration dataset from version-controlled seed files.

---

# 7. Synthetic City Generator

Build a deterministic synthetic city generator.

Start with approximately 150 infrastructure nodes, then support larger datasets.

Generate realistic-looking but fictional infrastructure networks with:

- Multiple power distribution paths
- Water supply dependencies
- Critical hospitals
- Backup power systems
- District populations
- Road connectivity
- Capacity constraints
- Redundant and nonredundant infrastructure

Use fixed random seeds for reproducibility.

Clearly label all generated data as synthetic.

Avoid presenting fictional infrastructure information as real Nairobi infrastructure.

Provide several benchmark cities with known failure scenarios and expected outcomes.

---

# 8. Cascading Failure Simulation Engine

This is one of the most important components.

Build a deterministic simulation engine that evaluates infrastructure failures over time.

The simulation must use the infrastructure graph and explicit domain rules.

### Required behavior

When an infrastructure component fails:

1. Identify directly connected dependencies.
2. Traverse downstream dependency paths.
3. Evaluate whether affected facilities have alternatives.
4. Check backup capacity and remaining duration.
5. Calculate service availability.
6. Propagate failures when relevant thresholds are crossed.
7. Advance the simulation clock.
8. Update affected facilities and population estimates.
9. Produce a structured incident timeline.
10. Record the graph evidence supporting each result.

### Example

A substation fails.

A connected water pump loses electricity.

The pump's backup generator operates for 30 minutes.

After the generator runs out, the pump stops.

A hospital receives insufficient water from its remaining supply.

The hospital is marked at risk according to a documented service threshold.

The system must distinguish between:

- Failed
- Operational
- Degraded
- At risk
- Recovering

Do not treat every connected node as automatically failed.

Model redundancy, capacity, thresholds, and delays.

Ensure the simulator handles cycles without infinite propagation.

Simulation results must be reproducible from the same graph version, scenario, parameters, and random seed.

---

# 9. AI Incident Investigator

Build an agent that investigates infrastructure incidents.

The agent must be able to use tools such as:

- Query infrastructure graph
- Retrieve node details
- Trace dependency paths
- Inspect capacity and backup information
- Run a failure simulation
- Compare incident scenarios
- Generate candidate interventions
- Evaluate recovery plans
- Retrieve evidence supporting conclusions

### Example user request

"What happens if Substation S-04 fails for six hours, and how can we prevent hospitals from losing water?"

The agent should:

1. Identify the relevant infrastructure component.
2. Query its dependencies.
3. Retrieve relevant backup and capacity information.
4. Run the simulation.
5. Identify critical service disruptions.
6. Investigate feasible recovery options.
7. Compare alternatives.
8. Explain the recommended strategy.

Every important conclusion must reference a graph entity, relationship, simulation result, or documented assumption.

Do not let the LLM fabricate impact numbers.

---

# 10. Autonomous Recovery Planning

Build a recovery planner capable of generating and evaluating alternative interventions.

Examples:

- Activate backup generators.
- Restore a failed substation.
- Reroute water supply.
- Switch to a redundant electricity connection.
- Prioritize repairs to critical facilities.
- Deploy limited emergency resources.

Represent recovery actions with explicit:

- Preconditions
- Costs
- Resource requirements
- Execution durations
- Capacity effects
- Operational constraints
- Expected outcomes

### Planning objective

Find feasible recovery plans that minimize a weighted combination of:

- Critical service disruption
- Population impact
- Recovery time
- Resource consumption
- Operational cost

Allow users to adjust objective weights.

### Independent verification

The recovery planner must not grade its own recommendations.

Every candidate plan must be executed against the deterministic simulation engine.

Reject plans that violate resource, capacity, timing, or safety constraints.

Compare accepted plans against:

1. No intervention.
2. A simple greedy recovery baseline.
3. At least one alternative planning strategy.

Report the actual measured difference in outcomes.

Do not claim an AI plan is better unless evaluation demonstrates it.

---

# 11. Interactive RippleCity Dashboard

Create a polished, responsive interface that makes the system easy to understand.

### Main layout

**Left navigation**

- Overview
- City Map
- Graph Inspector
- Incidents
- AI Investigator
- Recovery Planner
- Simulations
- Benchmarks
- Settings

**Central workspace**

An interactive city map displaying infrastructure facilities and their connections.

**Right panel**

An AI Incident Investigator showing analysis, evidence, and recommended interventions.

**Bottom panels**

- Incident timeline
- Dependency graph
- Simulation playback controls

### Visual status

Use consistent colors:

- Red: failed
- Orange: at risk
- Yellow: degraded
- Green: operational
- Blue: recovering

Provide accessible text labels in addition to color.

### Interaction

Users must be able to:

- Select infrastructure components.
- Inspect their properties.
- Simulate failures.
- Observe cascading consequences.
- Ask the AI questions.
- Compare recovery strategies.
- Apply recovery plans within a simulation.
- Reset scenarios.
- Inspect graph evidence.

The dashboard must be connected to the real backend and persisted graph.

No fake buttons, hardcoded success responses, or fabricated live metrics.

Prioritize working functionality over unnecessary animation.

---

# 12. The Most Important Demonstration

Create a reproducible demonstration called:

**The Six-Hour Substation Failure**

Scenario:

A fictional city's electrical substation fails.

Several downstream infrastructure components depend on it.

Some facilities have backups, while others do not.

At least one hospital is indirectly affected through a water supply dependency.

### Required demonstration sequence

1. Display the operational city.
2. Select the substation.
3. Trigger a six-hour failure.
4. Show the graph dependency traversal.
5. Animate the simulated consequences over time.
6. Identify critical facilities at risk.
7. Ask the AI Investigator to propose recovery strategies.
8. Generate multiple feasible plans.
9. Evaluate the plans independently.
10. Display the best feasible plan and its evidence.
11. Compare outcomes before and after intervention.
12. Modify one infrastructure relationship.
13. Re-run the same scenario.
14. Demonstrate that the outcome changes appropriately.

The final demonstration must show that changing the Relate graph changes the system's conclusions without modifying application code or hardcoded scenario responses.

---

# 13. Scientific Validation and Benchmarking

Build a validation suite rather than relying on visual demonstrations alone.

### Test categories

**Graph correctness**

- Node and relationship integrity
- Relationship provenance
- Query correctness
- Persistence
- Restart recovery

**Ingestion correctness**

- Entity extraction precision and recall
- Relationship extraction precision and recall
- Duplicate detection
- Conflict handling

**Simulation correctness**

- Expected failure propagation
- Backup duration handling
- Capacity constraints
- Recovery effects
- Cycle handling
- Deterministic replay

**Planning correctness**

- Plan feasibility
- Resource constraints
- Valid intervention sequencing
- Baseline comparisons

**Agent reliability**

- Correct tool selection
- Evidence grounding
- Unsupported claims
- Error recovery
- Consistency with simulation outputs

### Target metrics

Use the following as engineering goals, not presumed achievements:

- At least 95% dependency identification accuracy on held-out synthetic scenarios.
- 100% validity among accepted recovery plans.
- 100% reproducibility for deterministic scenarios.
- Zero unsupported infrastructure relationships in final incident reports.
- 100% successful persistence and restart tests.
- No unhandled crashes during the demonstration workflow.

Measure these targets using automated tests.

Report actual results even when they fall below the targets.

---

# 14. Graph Ablation Experiments

Implement experiments proving that the graph contributes meaningful value.

### Experiment A: Graph versus flat data

Compare dependency identification using:

- Connected graph traversal
- A deliberately limited flat-record baseline

Use the same underlying infrastructure facts.

Explain the limitations of each baseline fairly.

### Experiment B: Graph mutation

Change or remove a relationship.

Re-run the same incident.

Verify that the impact assessment changes when the modified relationship affects the scenario.

### Experiment C: Recovery planning

Compare:

- No intervention
- Greedy baseline
- Graph-informed planning

Evaluate all strategies using the same simulator and constraints.

### Experiment D: Scale

Benchmark graph traversal and simulation performance at approximately:

- 150 nodes
- 1,000 nodes
- 5,000 nodes
- 10,000 nodes

Record latency, memory consumption, and success rates.

Do not assume that all sizes will perform equally well.

---

# 15. Security and Reliability

Implement:

- Input validation
- Safe file handling
- Environment-based secret management
- Restricted graph mutation operations
- Read-only access for general graph queries
- Controlled write permissions
- Structured error handling
- Logging
- Simulation timeouts
- Resource limits

Do not execute arbitrary LLM-generated database commands with unrestricted privileges.

The application must never control real infrastructure.

All recovery actions are simulated recommendations.

---

# 16. Testing and Execution

Use an automated test framework appropriate for each subsystem.

Recommended tools:

- Pytest for backend testing
- Vitest for frontend unit testing
- Playwright for browser end-to-end testing

Test the actual running application.

Do not rely exclusively on mocks.

### Mandatory end-to-end tests

1. Application starts successfully.
2. Synthetic city loads.
3. Relate graph contains expected entities.
4. Graph Inspector displays stored relationships.
5. New relationship persists after restart.
6. Infrastructure failure triggers simulation.
7. Cascading effects match expected results.
8. AI Investigator retrieves relevant graph evidence.
9. Recovery planner produces feasible alternatives.
10. Independent simulation validates recovery outcomes.
11. Graph mutation changes relevant conclusions.
12. Application handles invalid inputs safely.

Fix failures and rerun the affected tests.

After significant changes, rerun the full regression suite.

---

# 17. Repository Structure

Use a clear, maintainable structure similar to:

```text
ripplecity/
├── guide.md
├── README.md
├── frontend/
│   ├── src/
│   └── tests/
├── backend/
│   ├── api/
│   ├── agents/
│   ├── graph/
│   ├── ingestion/
│   ├── simulation/
│   ├── planning/
│   └── tests/
├── datasets/
│   ├── synthetic/
│   └── benchmarks/
├── scripts/
├── docs/
│   ├── architecture.md
│   ├── graph-schema.md
│   ├── simulation-model.md
│   ├── validation-report.md
│   └── hackathon-submission.md
├── .env.example
└── LICENSE
```

Adapt this structure where necessary.

Do not commit credentials, private keys, or unnecessary generated files.

---

# 18. Implementation Order

Follow this sequence.

### Phase 1 — Research and foundation

Verify hackathon requirements, inspect Relate, select compatible dependencies, and initialize the repository.

**Success:** The application connects to a working persistent Relate store.

### Phase 2 — Graph construction

Implement schema, synthetic datasets, ingestion, relationship validation, and graph inspection.

**Success:** The graph is queryable, inspectable, and persistent.

### Phase 3 — Simulation engine

Implement deterministic infrastructure failure propagation.

**Success:** Known synthetic incidents produce correct, reproducible results.

### Phase 4 — Recovery planner

Implement candidate interventions, feasibility checks, and plan comparisons.

**Success:** The system identifies valid interventions and independently measures their effects.

### Phase 5 — AI Investigator

Connect the agent to graph and simulation tools.

**Success:** The agent answers infrastructure questions with traceable evidence and verified numerical results.

### Phase 6 — Frontend

Build the complete interactive city dashboard.

**Success:** A user can perform the entire incident investigation and recovery workflow through the browser.

### Phase 7 — Validation

Run unit, integration, persistence, end-to-end, benchmark, and ablation tests.

**Success:** Acceptance criteria are satisfied or remaining failures are explicitly documented.

### Phase 8 — Submission readiness

Prepare documentation, reproducible installation instructions, demonstration assets, and the hackathon submission.

**Success:** An independent developer can clone the repository, run RippleCity, inspect the graph, and reproduce the central demonstration.

---

# 19. Definition of Done

RippleCity is complete only when:

- The application runs locally.
- Relate is genuinely integrated.
- Infrastructure data persists across restarts.
- Relationships are inspectable.
- Graph ingestion works.
- Cascading failure simulation works.
- Recovery planning works.
- AI investigation uses real graph evidence.
- The interactive dashboard works end to end.
- Graph mutations affect the correct simulation results.
- Automated validation runs successfully.
- Benchmark results are documented.
- Setup instructions are reproducible.
- The hackathon demonstration is ready.

A visually complete frontend without working simulation and graph integration is not acceptable.

A working backend without a usable demonstration interface is also not acceptable.

Do not report completion based solely on successful compilation or unit tests.

---

# 20. Continuous Progress and Reporting

Maintain the following sections in `guide.md` throughout development:

- Current implementation phase
- Completed features
- Remaining features
- Architectural decisions
- Test results
- Known defects
- Blockers
- Next actions

Update these sections as work progresses.

At the end of each phase:

1. Run relevant tests.
2. Record the results.
3. Identify defects.
4. Fix defects where possible.
5. Confirm that previously working features still function.
6. Proceed to the next phase.

Do not mark an untested feature as complete.

If external credentials, unavailable services, or missing permissions block progress, document the exact blocker and continue with independent work that can be completed safely.

Do not invent test results or claim external integrations were verified when they were not.

---

# 21. Final Deliverables

Produce:

1. Complete RippleCity source code.
2. Persistent Relate integration.
3. Working synthetic city datasets.
4. Infrastructure graph ingestion pipeline.
5. Cascading failure simulator.
6. AI Incident Investigator.
7. Recovery planning engine.
8. Interactive frontend.
9. Automated test suite.
10. Reproducible benchmark suite.
11. Architecture documentation.
12. Graph schema documentation.
13. Simulation methodology documentation.
14. Validation report with actual results.
15. Hackathon submission documentation.
16. Demonstration instructions and, where possible, recorded demonstration assets.

Do not claim that a video has been recorded or a submission has been published unless those actions actually occurred.

---

# 22. Final Success Standard

The defining achievement is not the number of infrastructure nodes, the sophistication of the interface, or the complexity of the AI model.

**The defining achievement is demonstrating that RippleCity can understand a connected infrastructure system, predict the consequences of a failure under explicit simulation assumptions, identify feasible recovery actions, and prove the value of its recommendations through independent evaluation.**

The application should convincingly answer four questions:

1. **What failed?**
2. **What else will be affected, and why?**
3. **What can we do about it?**
4. **How do we know the proposed intervention actually improves the outcome?**

Every answer must be supported by graph evidence, simulation results, or explicit assumptions.

The project is successful when another developer or hackathon judge can independently reproduce these results.

## EXECUTION INSTRUCTION

Create `guide.md` immediately.

Save this complete directive.

Verify the current Relate documentation and hackathon requirements.

Initialize the repository.

Begin implementation with the persistent graph foundation.

Continue through the phases, testing and validating each component before proceeding.

Make independent engineering decisions where appropriate.

Prioritize correctness, graph-native functionality, reproducibility, and a compelling end-to-end demonstration.

**Build RippleCity as a real, working system—not a mockup or proof-of-concept interface.**
