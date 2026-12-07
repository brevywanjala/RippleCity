# RippleCity city scenario report

Generated from `datasets/synthetic/rippleford_160.json`: 153 nodes, 304 relationships, seed 42.
Each case runs a 6-hour outage simulation at 15-minute resolution.
All figures are synthetic model outputs. Population units can overlap across assets because residents are not individually identified.

| Scenario | Connection/property/action changed | Events | Population-minutes | Change vs baseline | Final affected units | H-02 at-risk time | Critical facility outage min |
|---|---|---:|---:|---:|---:|---:|---:|
| `baseline_substation_outage` | No graph changes | 22 | 54,300,000 | +0.0% | 160,000 | +75.0 min | 690 |
| `standby_substation_tie_switch` | SWITCH_TIE_LINE at +15 minutes on SUB-04 | 17 | 18,000,000 | -66.9% | 50,000 | None | 360 |
| `primary_power_edge_removed` | SUB-04 -[POWERS]-> WP-03: is_active=False | 22 | 54,300,000 | +0.0% | 160,000 | +75.0 min | 690 |
| `pump_to_hospital_water_edge_removed` | WP-03 -[SUPPLIES_WATER_TO]-> H-02: is_active=False | 22 | 57,600,000 | +6.1% | 160,000 | +45.0 min | 720 |
| `connected_to_tie_removed_control` | WP-06 -[CONNECTED_TO]-> WP-03: is_active=False | 22 | 54,300,000 | +0.0% | 160,000 | +75.0 min | 690 |
| `pump_backup_extended` | WP-03.backup_duration_minutes: 30.0 -> 120 minutes | 22 | 44,400,000 | -18.2% | 160,000 | +165.0 min | 600 |
| `backup_refuel_at_start` | ACTIVATE_BACKUP_FUEL at +0 minutes on WP-03 | 23 | 34,500,000 | -36.5% | 160,000 | +255.0 min | 510 |
| `backup_refuel_after_threshold` | ACTIVATE_BACKUP_FUEL at +105 minutes on WP-03 | 28 | 34,500,000 | -36.5% | 160,000 | +75.0 min | 510 |
| `pump_failure_direct` | No graph changes | 4 | 39,600,000 | -27.1% | 110,000 | +45.0 min | 360 |
| `hospital_failure_direct` | No graph changes | 1 | 39,600,000 | -27.1% | 110,000 | +0.0 min | 360 |

## Reading the results

The water-service edge test checks service loss when the hospital loses its final water supplier. The primary power edge case is a redundancy test: remaining supplier paths keep the modeled impact unchanged. The explicit substation tie switch is capacity-aware and only takes effect when requested. The water-pump `CONNECTED_TO` control remains unchanged because pump-to-pump transfers are not currently modeled.
Early and late backup refueling compare the same initial outage with a deterministic action schedule. A late action does not remove a threshold event already recorded.

Machine-readable output: `datasets/benchmarks/city-scenario-results.json`.
