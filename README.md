# RippleCity

RippleCity is a local infrastructure resilience workbench. It stores a fictional city's dependency graph in embedded Relate, simulates cascading failures deterministically, compares recovery plans, and presents graph-backed investigation evidence.

All bundled entities, locations, capacities, and network relationships are synthetic demonstration data. They are not operational guidance for a real city.

## Run locally from Command Prompt

Prerequisites: Python 3.11 or newer and Node.js 20 or newer.

Open two CMD windows in the repository root. In the first, start the backend:

```cmd
scripts\run_backend.cmd
```

In the second, start the dashboard:

```cmd
scripts\run_frontend.cmd
```

Open `http://127.0.0.1:5173`. The API is at `http://127.0.0.1:8000`; interactive API docs are at `http://127.0.0.1:8000/docs`. Leave both windows open while using the app. To stop a server, focus its CMD window and press Ctrl+C. The Relate store allows one writer process at a time, so stop an existing backend before starting another against the same database.

The launchers create the Python virtual environment, install dependencies, seed Relate, and start each service. If you changed Python dependencies, run `.venv\Scripts\python.exe -m pip install -r requirements.txt` from the repository root.

## Workflow

- Inspect the synthetic network and select a node to view its attributes and direct dependencies.
- Change an asset's operational status in the inspector; the dashboard writes the update to Relate.
- The overview opens on a custom, locally drawn schematic of fictional Rippleford, styled like a street map but using no real-world map tiles or locations. Zoom focuses on the selected asset to reveal nearby infrastructure dependencies; drag to pan, pinch on touch screens, or use the mouse wheel to zoom. Connection colors distinguish healthy, degraded, failed, and offline paths; all seeded assets and relationships are synthetic.
- Run a failure simulation, use previous/next event or click an event row to seek the clock and recenter the map, and scrub the six-hour timeline.
- The translucent field-report panel opens when you run a scenario. Play at 1×/5×/20× or scrub the timeline; narration is grounded in actual graph links and simulator events. The demo clock labels minute zero as 10:00.
- Use **Try this fix** to replay the incident with a recovery strategy's actual interventions; compare the baseline and up to two trials at the same minute. Select **Independently verify this plan** to persist the candidate, actions, decision, and measured outcome in Relate, then open the stored trace.
- Use the six-stage city failure story: click a timeline transition or affected map asset to inspect its incoming/outgoing Relate links and simulator explanation.
- In the field report, compare the same intervention at multiple times, including no action. Metrics are model outputs at the configured timestep.
- In What If, disconnect/reactivate an existing power, water, connection, or backup edge, or change the selected asset's capacity. A Relate branch manifest records the changed graph version; the base graph stays intact while the changed copy is freshly simulated and compared.
- Compare graph-aware and baseline recovery plans, each evaluated by the deterministic engine. The standby substation tie-line switch is capacity-aware; pump-to-pump `CONNECTED_TO` transfers are not simulated.
- Ask the incident investigator about an asset using its explicit graph ID, such as `SUB-04`.
- Add or inspect graph data through the API documentation.


The server running on port 8000 must be restarted to load updated endpoints. Close the terminal running the current backend with Ctrl+C, then from the project root run:

```cmd
.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

The Relate store permits one writer process at a time; do not start a second backend against the same database.
## Components

- `backend/graph`: typed schema and persistent Relate client
- `backend/ingestion`: JSON, CSV, and report ingestion with conflict and uncertainty handling
- `backend/simulation`: deterministic cascade and intervention engine
- `backend/planning`: constrained recovery alternatives and independent evaluation
- `backend/agents`: graph-grounded incident investigation
- `backend/api`: HTTP interface
- `frontend`: React and TypeScript operations dashboard
- `docs/api.md`: endpoint contract
- `guide.md` and `GuideV2.md`: broad implementation and cinematic/temporal acceptance trackers
- `docs/temporal-simulation.md`: units, time resolution, and measured metric limits
- `docs/cinematic-storyboard.md`: browser story scenes and working controls
- `docs/agent-contracts.md`: investigator, planner, verifier inputs and outputs
- `docs/city-scenario-report.md`: deterministic connection, backup, outage, and intervention matrix results
- `datasets/scenarios/city_resilience_matrix.json`: reproducible scenario cases

## Validation

```cmd
.venv\Scripts\python.exe -m pytest backend/tests
.venv\Scripts\python.exe -m scripts.run_validation
cd frontend
npm install
npm run typecheck
npm run build
```

For a headless browser flow (requires Node.js 24 and Microsoft Edge or Chrome), keep both CMD servers running and run `npm run e2e` from `frontend`. It checks incident playback, recovery, independent verification and Relate retrieval, then graph branching and synchronized map comparison. Restart the backend after source changes so the test reaches the current verification routes.

The benchmark and its scope limitations are described in [`docs/validation-report.md`](docs/validation-report.md). Current hackathon research and the remaining external submission steps are in [`docs/hackathon-readiness.md`](docs/hackathon-readiness.md); a timed recording outline is in [`docs/demo-script.md`](docs/demo-script.md).

The local app is runnable end to end with a deterministic graph-grounded investigator. Configurable LLM synthesis, external map tiles, and public deployment configuration are not included. Public GitHub publication and the demo recording are contest-submission tasks; they are not performed by the local setup scripts.





## Fictional city map

The map uses a single fixed coordinate plane for roads, parcels, buildings, assets, and dependency endpoints. Drag to pan; pinch or wheel to zoom around your fingers or cursor. Street and building details appear as you zoom in. Labels avoid overlapping, and the default connection layer shows the selected asset's dependencies. Use the layer menu for all connections, **Find asset** for building detail, **Fit city** for the overview, and **Expand map** for more space. Arrow keys pan the focused map; + and - zoom. Streets and buildings are illustrative fictional geometry; dependency links come from Relate and are not surveyed pipe/cable routes.

Run `node scripts/map_e2e.mjs` from the repository root with both servers running to check mouse dragging, anchored wheel zoom, touch pinch, building/marker/endpoint alignment, and overview clutter.

## Judge demo and Relate inspection

Click **Start guided judge demo** for the five-chapter walkthrough. See [the judging guide](docs/judging-guide.md) for scoring criteria, inspection steps, model limits and evidence export. Run `node scripts/judge_e2e.mjs` from the root with both servers running to check the full flow, persisted evidence retrieval, the no-action control and reset.

Relate runs embedded in the Python API using persistent **directory storage** at `data/ripplecity.relate/` by default (`RELATE_DB_PATH` overrides it). This keeps infrastructure and investigation history available after restart. The guided demo reads records back through GET endpoints so judges can inspect persisted evidence. One API writer process owns each store.

### Included submission store

`data/submission.relate/` is a clean, persistent Relate directory seeded from `datasets/synthetic/rippleford_160.json` using `relate-db==1.0.0`. It contains 153 synthetic infrastructure assets and 304 relationships, without local investigation history. Git ignore rules include this snapshot and exclude runtime databases and `.cypherlite.writer` files. Keep all snapshot contents, including its hidden `.cypherlite` directory, `.cypherlite.lock` storage-role metadata and `wal` files, together. A copied snapshot was reopened and its node/relationship counts verified before submission packaging.

To inspect the bundled snapshot through the app, copy it to a working directory and launch the backend from CMD:

```cmd
xcopy data\submission.relate data\submission-inspect.relate\ /E /I /H
set RELATE_DB_PATH=data\submission-inspect.relate
.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Use a fresh destination for the copy, and stop any backend already using port 8000 first. Start the frontend normally, then inspect the assets and dependencies or run the guided judge demo. The app writes history to the working copy, preserving the bundled snapshot. The standard launchers independently seed the same city into the default runtime store.
