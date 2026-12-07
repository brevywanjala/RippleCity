# Temporal simulation model

RippleCity's current engine is a deterministic fixed-step simulator. The default step is 15 minutes; API inputs must be positive whole minutes, and the delay experiment currently caps resolution at 60 minutes. Simulation time is independent from browser playback speed. The reporter clock labels minute zero as 10:00 for the demo; this is a display convention, not a timezone or wall-clock event.

## State and transition rules

Each infrastructure node starts from its Relate status and properties, including capacity, demand, backup duration, backup fuel fraction, service threshold, population served, and failure propagation delay. The engine advances every node in deterministic ID order and evaluates active graph relationships in deterministic order. The same graph content, scenario configuration, and scheduled interventions produce stable scenario and event IDs.

The engine snapshots each node's service state after every fixed step. Events are emitted when a status transition occurs. Each event carries a graph version, scenario ID, rule ID, event ID, triggering adverse event references where known, a hashed event input record, output status change, and graph evidence references. This is transition evidence, not a complete serialized copy of every dynamic variable at each event.

Power outage and backup behavior use `backup_duration_minutes × backup_fuel_level` as the available reserve interval. Water pumps and treatment plants with no active power supplier are treated as unpowered. Hospitals with no active water supplier consume their modeled internal reserve and can cross the at-risk threshold. Hospitals carry a modeled water reserve. Service ratios and node-specific thresholds determine degraded and at-risk states. The current rule set does not yet represent explicit travel-time routing, shared crews, resource contention, hysteresis, or arbitrary event-queue ordering; the fixed-step resolution limits event-time precision.

## Impact metrics

Population-minutes disrupted are computed as the sum over each interval of the snapshot's affected population-served units multiplied by the fixed timestep. If multiple affected assets serve the same residents, the current dataset has no resident identity/overlap model to deduplicate those populations. The result is therefore a synthetic model measure. Critical-facility outage-minutes count at-risk, failed, or degraded hospitals and emergency facilities at each interval.

Delay analysis runs the same initial failure with no action and with the requested action applied at each sample. A reported latest safe intervention is only the latest tested sample with no modeled critical transition; it is not interpolated and is explicitly bounded by timestep resolution. Late interventions retain adverse events already recorded in the preceding replay.

## Reproducibility

The engine hashes canonical graph content for `graph_version`, and scenario configuration plus that graph version for `scenario_id`. Event IDs are scenario-scoped and ordered. Relate stores the append-only run event list and final summary so a run can be inspected after restart. Browser play rate only changes how quickly snapshots are presented.
