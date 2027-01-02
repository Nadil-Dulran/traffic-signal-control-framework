# Fixed-Time Traffic Signal Baseline

Run from the repository root:

```sh
.venv/bin/python -m experiments.baselines.fixed_time \
  --scenario grid9x9 \
  --seed 7 \
  --duration 600 \
  --runs 3
```

Supported scenario names are `grid9x9`, `grid3x3`, `grid2x2`, `Katunayake`, and
`RealMapRajagiriyaToKollupitiya`. The default is `grid9x9`. Run `--help` for
available options. Independent runs use successive seeds beginning at the
specified base seed. Results are written as JSON under
`results/metrics/fixed_time/`; `--output` can select a different JSON path.

Static traffic-light programs run unchanged using the phase sequence and
durations in their SUMO network files. For actuated programs, the controller
creates an in-memory static program per intersection. The source phase order,
signal states, and yellow/all-red durations are retained. Each green phase's
configured duration is used as the nominal green time, clamped to configured
`minDur` and `maxDur`. If bounds are missing, the configured phase duration is
the upper bound and the controller's configured minimum-green value is the
lower bound. This deterministic conversion does not use traffic observations.
No SUMO network file is changed.

## Metrics

- `average_waiting_time_seconds`: arithmetic mean of SUMO tripinfo
  `waitingTime` over completed vehicles.
- `average_travel_time_seconds`: arithmetic mean of tripinfo `duration` over
  completed vehicles.
- `average_queue_length_vehicles_per_lane`: mean halting-vehicle count across
  every lane and every post-step sample.
- `completed_vehicles` and `vehicles_arrived`: count of vehicle IDs SUMO
  reports arriving during the run.
- `throughput_completed_vehicles_per_hour`: completed vehicles divided by
  actual simulation duration in hours.
- `total_simulation_duration_seconds`: actual SUMO clock-time advanced.

Waiting and travel-time averages are `null` when tripinfo is unavailable or
there are no completed trips; queue length is `null` if no lane samples exist.
These values are not replaced with zero. Throughput is `null` only if no
simulation time elapsed; a run with zero arrivals has a genuine throughput of
zero.

The result records each run's scenario, SUMO config, seed, requested duration,
controller schedule/configuration, and metrics. SUMO's seed does not guarantee
bit-for-bit reproducibility across SUMO versions/builds, platforms, or scenario
and demand-file changes.
