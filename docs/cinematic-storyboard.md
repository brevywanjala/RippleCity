# Cinematic storyboard and interaction contract

The browser demo uses a schematic dependency map and a translucent right-side field report. City assets, topology, populations, and times are synthetic. The panel is a narrated reading experience; it does not synthesize voice or invent events.

1. **The city:** describe the seeded asset/link counts and show a few actual active power and water relationships from the loaded graph.
2. **The failure:** identify the selected initiating asset and show the deterministic scenario horizon.
3. **The cascade:** play or scrub the fixed-step timeline; show affected assets, impact summary, and selected event's rule/evidence.
4. **Investigate:** select an affected node to read its consequence and direct Relate links.
5. **Try a fix:** execute named planner strategies through a fresh deterministic simulation and show cost/risk outputs and run IDs.
6. **Act or wait:** run identical scenarios at sampled intervention times and show population-minutes, critical failure time, improvement, and sampled safe-time resolution.
7. **Branch and inspect:** edit an edge/capacity in a copied graph version; persist its manifest and run history while preserving baseline graph/history.

Controls include play/pause, 1x/5x/20x playback, scrub, previous/next event, replay, affected-asset selection, recovery trial and independent verification, delay analysis, and graph branch/replay. Event rows seek the clock to their timestamp. Selecting an asset recenters the map. Baseline and up to two recovery trials show synchronized full-network dependency maps and critical-asset status rows. Full-size interactive street-map branch panes and a full graph-record browser remain incomplete. The repeatable headless E2E flow is `npm run e2e` from `frontend`. The clock begins at the demo label 10:00. Reduced-motion preferences disable animation.

Motion should be treated as presentation only. Every status, event, metric, and evidence reference is read from the simulation result or stored Relate graph. Respect reduced-motion preferences before adding further animation.
