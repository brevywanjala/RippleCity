# RippleCity: judge inspection guide

Start the backend and frontend using the CMD commands in README, then open http://127.0.0.1:5173 and click **Start guided judge demo**. The five chapters take you from a dependency to a simulated consequence, a response, and a retrieved Relate record. All infrastructure and outcomes are synthetic.

| Published criterion | Weight | Where to inspect | What to look for |
| --- | ---: | --- | --- |
| Relate and connected context | 30 | Dependency chain; Inspect evidence; Verify & inspect | Infrastructure links, persisted investigation, ordered actions and stored outcomes. Expand the record panels for actual GET responses. |
| Functionality and completeness | 25 | Follow the failure; Compare responses | Event seeking, current-run metrics, response alternatives and no-action control, feasibility verification, restart. |
| Usefulness | 20 | Intro and outcome comparison | A city resilience planner can explore which critical services depend on an asset and compare modeled responses. |
| Documentation and reproducibility | 15 | README; this guide; evidence export | CMD setup, store location, browser regression commands, current-run JSON evidence. |
| Creativity | 10 | Same-clock outcome switch; alternative responses | Connected utility reasoning with replayable decisions and inspectable consequences. |

## A reproducible inspection

1. Start the guided demo. Choose SUB-04 on the bundled graph. The introduction reports any non-operational starting assets; it does not silently reset operator edits.
2. Start the six-hour outage. Click Next consequence, or scrub the clock. The chain comes from active power/water links in the loaded graph.
3. Investigate. Inspect the evidence list and open the saved investigation. This GET reads back the persisted record, rather than merely echoing the POST response.
4. Test a response. Both comparison columns use the same graph version, outage and six-hour horizon. Change the map outcome while keeping the clock fixed. Results are computed from current runs, not hard-coded benchmark percentages.
5. Verify. Inspect the saved plan/actions/outcome and the original simulation. Download the evidence JSON.
6. Return to Inspect evidence and try Take no action. Its disruption should match the baseline. Restart clears the guided session while keeping recorded history in Relate.

## How Relate is used

Mode: persistent **directory**, default `data/ripplecity.relate/` (override with `RELATE_DB_PATH`). Directory storage keeps graph and investigation history available after application restart. Python loads embedded Relate in the API process; the dashboard reads and writes through typed endpoints. One writer process owns a store.

Infrastructure assets and directed dependencies support graph traversal and simulation. Investigation, simulation, verification and action records preserve the reasoning trail. Inspect through the guided UI, `/docs`, `/api/v1/investigations`, and `/api/v1/simulations/runs`. Do not open another writable database connection while the API owns the store.

## What the evidence establishes

Disruption is the sum of each interval's affected population units multiplied by interval length, excluding the terminal snapshot. Overlapping service populations are not deduplicated. Hospital timing is the first recorded at-risk or failed event; no event does not prove safety beyond the modeled horizon.

The verifier is a separate feasibility check and simulation replay. It uses the same underlying simulator, so acceptance is not external validation against a real city. The investigator and planner use deterministic logic; no external LLM is connected. Crew travel and shared-resource scheduling are not modeled.

## Repeatable browser checks

With both services running, from the repository root:

```cmd
node scripts/judge_e2e.mjs
node scripts/map_e2e.mjs
```

These checks use a separate headless Edge/Chrome profile. The guided test writes investigation/simulation/verification history but does not edit infrastructure. Screenshots are saved under `docs/`.

## Submission still requires

Public GitHub repository with topic `relate`, a publicly viewable 1?2 minute demo video, and clear setup and persistent-store inspection instructions. Include the persistent store or show it in the demo. Publication and recording remain external tasks. Clean-checkout installation still needs separate verification.

Criteria and submission requirements checked November 18, 2026: https://relate.devpost.com/
