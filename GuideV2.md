# RIPPLECITY — Guide V2
## Cinematic, Time-Dependent, Graph-Grounded Incident Simulation and Verified Recovery

**Status:** Implementation directive for the autonomous coding agent  
**Relationship to `guide.md`:** This document supplements the original guide. Preserve its persistence, ingestion, architecture, and testing requirements. Where scope conflicts, prioritize the end-to-end demonstration and the explicit acceptance gates here.  
**First action:** Save this file as `GuideV2.md` at the repository root, read `guide.md`, and update both files' progress sections as work advances.

## Judge experience update ? 2026-11-18

Validation: full backend suite **27 passed**. Guided browser checks passed against an isolated seeded store: introduction, causal events, persisted investigation, response comparison, verification retrieval, no-action control and restart. Infrastructure reads now exclude agent-context relationships; canonical graph hashes are independent of traversal order. Existing historical record hashes are preserved; newly generated runs use the corrected hashing.


- Added a dedicated five-chapter guided judge demo with map and narration side by side: introduction, causal events, persisted investigation evidence, live response comparison, and verification with stored outcome retrieval.
- Dependency chain is found from active power/water relationships for the chosen origin. The intro discloses existing non-operational starting assets. Reset clears the guided session without overwriting infrastructure or history.
- Comparisons use a shared clock and reject mismatched graph versions. Disruption is integrated over actual intervals, excluding the final snapshot; the UI explains overlapping population units. No fixed improvement percentages are inserted.
- Judges can inspect saved investigation/simulation/verification JSON and download a combined evidence file. The UI explains deterministic investigation and the limited meaning of model-based verification.
- Added docs/judging-guide.md, a two-minute recording runbook and revised transcript. External submission, clean-checkout validation, and the remaining engineering gates below are still outstanding.

## Map update ? 2026-11-18

- Replaced separate CSS/background and asset transforms with one SVG world coordinate system and camera. Buildings, asset markers, and dependency endpoints stay anchored together.
- Added fixed fictional parcels and streets, progressive building detail, facility symbols, collision-filtered labels, selected/all/hidden dependency layers, an expanded map, and fit-city/find-asset controls.
- Mouse drag, wheel zoom at the pointer, two-finger pinch at the midpoint, and keyboard navigation use the same camera. Real geographic data is not used; streets and buildings are illustrative and connections represent graph dependencies rather than surveyed utility routes.
- Browser regression `scripts/map_e2e.mjs` checks screen alignment after drag/wheel/pinch and limits overview clutter. It saves overview and building-detail screenshots in `docs/`.

## Implementation progress — 2026-11-13

### Update — 2026-11-17

- The overview now starts on the seeded normal operating city. A one-hour no-incident replay verifies all 153 assets remain operational at each 15-minute snapshot.
- Built a custom fictional city-map backdrop with a familiar street-map palette, districts, parks, a waterway, and zoomable synthetic infrastructure. No real-world map tiles or locations are used. Selecting an asset centers the dependency view; relationship colors distinguish healthy, degraded, failed, and offline paths.
- Corrected engine behavior for missing final utility supplier: water pumps/treatment plants with no power feed are treated as unpowered; hospitals with no water feed consume their modeled reserve and can reach `AT_RISK`. This prevents a disconnected edge from silently improving service by being ignored.
- Added `datasets/scenarios/city_resilience_matrix.json` and `scripts.run_city_scenario_matrix`; report: `docs/city-scenario-report.md`, data: `datasets/benchmarks/city-scenario-results.json`.
- Full backend suite: **26 passed in 34.48 seconds** with `python -m pytest backend/tests -q -p no:cacheprovider`. Frontend TypeScript typecheck passed. Production frontend build passes with `npm.cmd run build` using Vite config runner.
- Six-hour measured results: removing `WP-03 -[SUPPLIES_WATER_TO]-> H-02` moves H-02 first at-risk from +75 to +45 minutes and increases population-minutes 6.1%. Extending WP-03 backup from 30 to 120 minutes moves that event to +165 minutes and reduces population-minutes 18.2%. Refueling at +0 moves it to +255; refueling at +105 preserves the earlier +75 threshold event. Removing `SUB-04 -[POWERS]-> WP-03` has no net effect because alternate suppliers remain. Removing the pump-to-pump `WP-06 -[CONNECTED_TO]-> WP-03` edge also has no effect; pump transfer is not modeled.
- The new explicit `SUB-07 -[CONNECTED_TO]-> SUB-04` switch at +15 minutes reduces modeled population-minutes from 54.3M to 18.0M (-66.9%) and prevents the H-02 at-risk transition in this seed. It uses 75% of SUB-04 modeled demand based on edge capacity. This is a synthetic model result, not a real-city forecast or a guarantee of hackathon judging results. See `docs/city-scenario-report.md`.

- **Gate 1:** Relate persistence and restart tests exist and pass in the targeted suite. Simulation runs and scenario branch manifests are also stored as inspectable Relate records; the what-if path preserves base infrastructure and stores branch edits as a manifest.
- **Gate 2:** Fixed-step deterministic simulation includes graph/scenario/event identifiers and event evidence fields. Targeted simulation tests pass. Limits and units are recorded in `docs/temporal-simulation.md`.
- **Gate 3:** Delay analysis replays no action and sampled intervention times; it reports population-minutes, critical-facility outage-minutes, threshold timing, and resolution-limited safe samples. Browser controls include event seeking, playback speeds, replay, and delay comparison.
- **Gate 4:** Independent verifier rejects undersized generation and runs accepted proposals through the simulation. Candidate plan, ordered actions, decision, violations, outcome, graph version, asset links, and verification run are persisted in Relate and can be retrieved. Broad autonomous replanning remains incomplete.
- **Gate 5:** The reporter narrates loaded city relationships and computed events; it provides play/pause, 1x/5x/20x, scrub, replay, event seeking, evidence, recovery trials, delay comparison, graph branching, and same-minute critical-chain map/status comparisons. Asset selection recenters the map. The synchronized comparison now renders the full dependency graph for baseline and tested branches. Full-size interactive street-map panes and a full graph-record browser remain incomplete.
- **Gate 6:** Scenario ablations and benchmarks are documented and labeled as one-seed synthetic measurements. A repeatable Edge/Chrome browser E2E now covers playback, recovery, independent verification and stored trace retrieval, graph branching, and synchronized maps. A recorded demo remains outstanding.
- Latest full validation: `python -m pytest backend/tests -q -p no:cacheprovider` - **26 passed in 34.48 seconds**. `npm.cmd run typecheck -- --pretty false` - **passed**. The city matrix includes ten scenarios; the standby tie switch has a separate measured result above.
- Live delay smoke on a seeded isolated graph, 2-hour SUB-04 outage / WP-03 backup activation: +0/+30 minutes reduced modeled population-minutes by 62.3%; +75 by 31.1%; +105 by 10.4% versus no action. These are one synthetic sample run, not general performance claims. Safe time is sampled and measured against first hospital/emergency at-risk threshold.
- Updated API changes are not available on the already-running port 8000 process. Windows denied listener/process enumeration, and its Relate writer lock prevents a second process from opening the live database. Restart the existing backend after stopping its own terminal process to load the current code.

### Remaining Gate 6 work

Full-size interactive street-map branch panes, explicit propagation scheduling and crew/resource contention, and an actual demo recording remain incomplete. The updated server code must be loaded by restarting the running backend process. Do not describe the project as finished or claim a competition outcome.

## 1. Mission and winning thesis
Build a polished, reproducible simulation in which a judge can watch a city fail, understand *why* the failure spreads through the Relate graph, intervene at different times, and see objectively verified changes in outcomes. The central innovation is **time-aware, evidence-backed autonomous recovery**—not a decorative city animation or an LLM narrating predetermined outcomes.

The demo must answer: What failed? What will fail next, and when? Why? What interventions are feasible now? What happens if we wait? Can a verifier prove the selected plan improves outcomes?

Never claim the project will win. Optimize for the published judging criteria, rechecking the official competition rules and technical documentation before implementation. Do not fabricate measurements, dependencies, event timings, or project completion.

## 2. Core cinematic experience: a simulation that tells a story
Build one complete, excellent scenario before expanding scope. Use a **fictional city** with clearly labeled synthetic infrastructure and populations.

### Scene A — Before the incident (0–12 seconds of demo)
- Start with a quiet, operational city map: roads, power substations, water pumps, hospitals, districts, and a few moving service indicators.
- A top strip displays simulation clock, current risk, affected population, critical facilities, and active incident count.
- Use a readable camera framing and gentle ambient motion. A 2.5D isometric map is acceptable; a photorealistic 3D city is not required.
- Allow the judge to select a facility and see its dependencies, backup capacity, and source provenance.

### Scene B — The triggering event (12–25 seconds)
- The user selects Substation S-04 and clicks **Simulate 6-hour outage**.
- The simulation clock starts at 10:00. The substation visibly changes to FAILED. A subtle camera focus and red pulse identify the incident.
- Animate downstream *dependency paths* from actual Relate query results; do not animate arbitrary nearby buildings.
- Show a short, plain-language event card: “10:00 — S-04 failed. Pump P-12 switched to backup power.”

### Scene C — The cascade (25–45 seconds)
- Time advances; events happen only when thresholds and delays are reached.
- 10:30 — backup generator fuel is exhausted (example only; derive actual time from model inputs).
- 10:31 — Pump P-12 stops; district water flow degrades.
- 10:45 — Hospital H-02 reaches a modeled water service threshold and becomes AT RISK.
- Camera pans or highlights the next affected facility. Event cards explain *what changed, why, and which graph path supports it*.
- The user can pause, scrub, replay, slow down, speed up, and click any event to inspect its evidence.

### Scene D — Autonomous investigation (45–60 seconds)
- The Investigator queries Relate, reconstructs the causal chain, and identifies the next critical threshold.
- Show a compact **Why this happened** panel with a clickable path: S-04 —POWERS→ P-12 —SUPPLIES_WATER_TO→ H-02.
- Display a separate rule explanation: “H-02 demand exceeds remaining supply after backup expires.”
- The LLM may narrate evidence but must not generate simulation timestamps or population numbers itself.

### Scene E — Intervene, wait, compare (60–95 seconds)
- Show a branching choice: **Deploy generator now**, **Reroute water**, **Repair substation**, **Wait 30 minutes**.
- Display resource constraints, dispatch delay, installation duration, capacity, and cost before applying a plan.
- The planner proposes options; an independent verifier runs each through the same deterministic simulator.
- Split-screen compares two or three *simulated timelines* from identical starting conditions.
- Highlight where outcomes diverge and why. Example: “Waiting 30 minutes allowed hospital reserves to cross the critical threshold before generator activation.”

### Scene F — Proof and inspection (95–120 seconds)
- Change one dependency or backup duration in **What-if mode**. Rerun the scenario with a new graph version.
- Show that event timing and recovery recommendations change as a consequence.
- Open the Relate Inspector: show persisted nodes, relationships, provenance, scenario and verified run records.
- End on a simple before/after comparison and an inspectable evidence chain.

This storyboard is a target demo flow, not permission to hardcode the displayed events. All displayed events must be computed from simulation inputs.

## 3. Visual language and interaction design
The interface must be legible in a 1–2 minute screen recording at ordinary laptop resolution.

**Layout:** 60–70% central city scene, compact right-side Investigator/Decision panel, top KPI strip, bottom event timeline. Graph Inspector and detailed tables appear on demand.

**Color and motion:** operational green, degraded yellow, at-risk orange, failed red, recovering blue. Always show textual status and accessible contrast. Use animation to indicate *change*, not constant decoration. Motion should be skippable and respect reduced-motion settings.

**Storytelling:** use short event captions with precise simulation times; cinematic camera focus on significant transitions; animated dependency traces; a clear visual separation between observed facts, modeled assumptions, and predicted consequences. No autoplay voice required; optional narration may read only grounded event summaries.

**Controls:** Play, Pause, Step Event, 1×/5×/20×, Scrub, Replay, Reset, Branch Here, Apply Intervention, Compare Branches, Why?, Inspect Graph. Every control must work. Scrubbing and branching must reconstruct state deterministically from snapshots/events, not mutate an inconsistent live state.

**Performance:** render only relevant nodes and edges by default; use viewport culling and clustered infrastructure layers for large cities. Preserve a fast, readable 150-node demo before attempting 10,000 nodes.

## 4. Temporal simulation engine — mandatory architecture
Implement a deterministic discrete-event simulator or an equivalently correct fixed-step simulator with documented timestep resolution. Prefer an event queue for efficient time-dependent changes.

### State and inputs
For each component model: operational state, service demand, supply capacity, backup capacity, remaining fuel or storage, repair state, geographic location, dependency rules, failure propagation delay, and recovery duration. Every quantity must have units.

Model:
- Event timestamps and ordered priorities for simultaneous events.
- Power supply availability and backup switching delay.
- Water flow/storage and hospital consumption over time.
- Minimum service thresholds, degradation states, and recovery hysteresis where appropriate.
- Crew availability, travel time (synthetic and explicit), repair duration, generator capacity, and resource contention.
- Alternative suppliers and redundancy; never equate a connected node with an automatically failed node.
- Conditional delays: a facility can remain operational for a period after its upstream supplier fails.

### Required event types
`COMPONENT_FAILED`, `BACKUP_ACTIVATED`, `BACKUP_EXHAUSTED`, `SUPPLY_DEGRADED`, `THRESHOLD_CROSSED`, `CREW_DISPATCHED`, `CREW_ARRIVED`, `REPAIR_STARTED`, `REPAIR_COMPLETED`, `REROUTE_ACTIVATED`, `SERVICE_RESTORED`, `PLAN_REJECTED`.

Each event must include: event ID, scenario ID, graph version, simulation time, affected node IDs, rule ID, triggering event IDs, input state snapshot/hash, output state change, and evidence references. Keep append-only event history for replay.

### Determinism
Same graph version + scenario configuration + random seed + action schedule must produce identical event sequences and numerical outcomes. Separate simulation time from wall-clock UI animation time. Use deterministic tie-breaking for simultaneous events. Reject invalid time jumps and negative capacities.

### Critical edge cases
Cycles, multiple suppliers, backup exhaustion during dispatch, interventions that arrive too late, overlapping repairs, conflicting actions, insufficient generator capacity, a recovered facility failing again, and events scheduled after the simulation horizon. Test all.

## 5. Delay is a first-class causal variable
The simulator must support an intervention at any chosen simulation time and quantify the consequences of delay.

For intervention `a` and start time `t`, compute `Outcome(a,t)` by replaying the identical baseline to time `t`, applying the action if feasible, then simulating forward.

Compare `Outcome(a, t=0)`, `Outcome(a, t=15min)`, `Outcome(a, t=30min)`, `Outcome(a, t=60min)` and no action. Use a *time-to-criticality* indicator and a **latest safe intervention time** when the model permits calculation. Do not present a safe deadline as certain if the scenario contains unresolved uncertainty.

Report at least:
- Peak affected population.
- Population-minutes of service disruption (integral of affected population over time).
- Critical facility outage-minutes and threshold crossings.
- Time to first critical failure.
- Time to restore each essential service.
- Intervention cost and resource utilization.
- Percentage improvement against no action and greedy baseline, computed from the same metric.

**Key demo:** Show that the same generator intervention at 10:10 protects H-02 but at 11:00 fails to prevent a modeled threshold crossing. These times are illustrative and must be recalculated from configured parameters.

## 6. Branching simulation and cinematic comparison
Implement **Branch Here**: pause at any event/time, fork a copy-on-write scenario, preserve baseline history, and apply alternative interventions without contaminating other branches.

Create a split-screen comparison: baseline vs Plan A vs Plan B, synchronized by simulation time. Show divergent statuses, event counts, impact curves, and critical turning points. Provide a **Difference explained** panel that identifies changed inputs/actions and graph paths causing different outcomes.

When the user edits a graph relationship, create a new graph version and a new scenario branch; preserve the original run and provenance. Never silently rewrite past event histories.

## 7. Multi-agent investigation, planning, verification
Use three roles with strict contracts:

**Investigator:** query Relate, retrieve dependencies and provenance, identify affected assets, ask the simulator for event forecasts, produce claims with citations to graph records and event IDs.

**Planner:** generate candidate interventions with explicit preconditions, dispatch/activation times, costs, capacity, and resource requirements. Can use heuristics, graph algorithms, or optimization libraries; LLM proposals are not inherently valid.

**Verifier:** a deterministic, independently invoked validation service—not merely another LLM—that checks graph version, action feasibility, constraints, and runs every candidate through the simulator. Reject invalid plans with machine-readable reasons. The Verifier must be able to contradict the Planner.

Persist `Incident`, `Observation`, `Claim`, `Evidence`, `CandidatePlan`, `Verification`, `SimulationRun`, `Action`, and `Outcome` records and their links in Relate where supported. The graph must show *why a plan was accepted or rejected*. Keep operational infrastructure and reasoning provenance logically distinct, even if stored in one persistent graph.

Never let agents directly execute unrestricted database writes or real-world infrastructure actions.

## 8. Required memorable demo: the rejected generator
Design a synthetic case where the Planner initially proposes an apparently attractive generator. The Verifier must discover its power capacity is below the pump's demand, reject the proposal, and explain the graph-backed constraint. The Planner then proposes a feasible reroute or a correctly sized generator. The Verifier tests the alternative and compares actual modeled outcomes.

This rejection must be the result of a real constraint check. Do not hardcode a fake rejection or predetermine the planner's response. For a reproducible demo, seed a candidate plan that the Verifier evaluates, then show autonomous replanning if available.

## 9. Relate as the non-substitutable core
Confirm current Relate APIs and persistence behavior from official documentation before coding. Do not assume a specific file extension or unsupported feature.

Use Relate for typed infrastructure entities, dependency relationships, provenance, graph version metadata, and inspectable investigation/verification records. Provide direct graph queries and independent persistence tests.

Prove the graph matters with ablations:
1. Remove or alter a critical dependency and observe the corresponding event path/timing change.
2. Compare a graph-informed investigation with a clearly described limited flat-record baseline using the same facts where possible.
3. Show an intervention rejected because of a relationship/property constraint retrieved from Relate.

A beautiful frontend that runs on hardcoded JSON while Relate sits unused fails acceptance.

## 10. Quantitative validation and fairness
Create ground-truth synthetic scenarios with known expected event sequences and service impacts. Write unit tests for every temporal rule and property-based tests for invariants.

**Mandatory automated tests:**
- Backup lasts exactly its configured duration within stated time resolution.
- A 15-minute dispatch delay shifts arrival and downstream effects correctly.
- An intervention before a critical threshold prevents it when capacity is sufficient.
- The same intervention after the threshold cannot retroactively erase the recorded impact.
- Insufficient capacity causes plan rejection.
- Two branches starting from identical state match until their first different action.
- Scrub/replay reconstructs the same state and event sequence.
- A graph mutation changes only relevant downstream effects.
- Persistence survives application restart.
- A cold clone plus documented seed scripts reproduces the core demonstration.
- No agent claim lacks a traceable source or labeled assumption.

**Target gates (not claimed results):** 100% deterministic replay on fixed scenarios; 100% feasibility of accepted plans; zero fabricated evidence paths; 100% passing critical E2E scenarios; measured dependency recall ≥95% on held-out synthetic cases. Record actual results and failures.

Benchmark no intervention, greedy repair-first, and graph-informed planning with identical resources and assumptions. Do not claim improvement without measured evidence. Use a clear metric such as population-minutes disrupted rather than cherry-picked screenshots.

## 11. Build order and stop/go gates
**Gate 1 — Durable graph:** Relate stores the synthetic city, supports inspection, and passes restart tests.

**Gate 2 — Correct temporal engine:** a 6-hour outage produces timestamped cascading events with deterministic replay; no AI required.

**Gate 3 — Branching and delay:** at least three intervention timings produce distinct, correct measured outcomes; late intervention cannot undo past harm.

**Gate 4 — Verified planning:** Planner submits candidates; Verifier rejects an infeasible generator and accepts a feasible alternative based on actual simulation.

**Gate 5 — Cinematic UI:** all six story scenes run in a browser with working controls and clickable evidence paths.

**Gate 6 — Competitive proof:** automated tests, graph ablations, benchmark tables, persisted evidence, installation instructions, and a 1–2 minute demo recording are ready.

Do not move to cosmetic polish until Gates 1–4 pass. If behind schedule, cut advanced 3D, large city generation, PDF ingestion, and extra incident types before cutting deterministic simulation, Relate persistence, or verification.

## 12. Deliverables and repository updates
Keep `guide.md` as the broad implementation specification and `GuideV2.md` as the authoritative cinematic/temporal demonstration specification. Create or update:

- `docs/temporal-simulation.md` — mathematical rules, units, thresholds, event ordering, assumptions.
- `docs/cinematic-storyboard.md` — six scenes, camera cues, timeline, controls, accessibility.
- `docs/agent-contracts.md` — Investigator/Planner/Verifier inputs and outputs.
- `docs/validation-report.md` — actual executed test results, failure cases, benchmarks, limitations.
- `datasets/scenarios/six-hour-outage.*` — reproducible seed scenario and expected milestones.
- `tests/` — backend, Relate persistence, temporal, branch/replay, and browser E2E tests.
- `README.md` — single-command local startup where feasible, environment requirements, demo replay, Relate inspection.

Use version control with small, testable milestones. Update progress and unresolved blockers in both guides. Do not assert completion until the full demo has been executed and independently verified.

## 13. Definition of success
A new judge can open RippleCity, watch a believable failure cascade unfold over simulated time, click any consequential event to see the Relate dependency and rule that caused it, ask an AI investigator what happens next, compare early versus delayed interventions, see an infeasible plan rejected by an independent verifier, and inspect the persisted evidence after restarting the application.

The same judge can alter one real graph relationship, rerun the scenario, and observe a causally appropriate, reproducible change without editing application code.

**Final instruction:** Create `GuideV2.md` now. Audit the existing implementation against Gates 1–6. Build the deterministic temporal engine and proof of delay first, then the verification pipeline, then the cinematic presentation. Execute tests, fix failures, record actual measurements, and prepare a short, compelling, reproducible hackathon demo. Never replace real functionality with animation or fabricated results.
