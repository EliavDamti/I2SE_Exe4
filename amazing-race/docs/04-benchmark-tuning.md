# Sprint 4 - Benchmarks, tuning and calibration

## Commands
```bash
python -m race.benchmark                          # tracks x scenarios, 60 s each -> runs/bench_<time>/results.csv|json
python -m race.benchmark --video clip.mp4         # real footage: lane found %, steering jitter, speed, FPS
python -m race.tune --trials 30 --seconds 20      # automatic control tuning in simulation -> configs/tuned.yaml
python -m race.calibrate --video clip.mp4 --out configs/calibrated.yaml   # learn lane width and dark level from a real clip
```
All numbers live in `configs/config.yaml`; every tool takes `--config <file>`. A typo in a key is an error, not silently ignored.

## Metrics
Laps, laps per minute, best / mean lap time, **lane departures**, mean and 95th-percentile lateral error from the lane center (cm, ground truth from the simulator), % of frames with the lane lost, processing ms (vision + control) and FPS.

## Benchmark scenarios (simulator)
`ideal`, `latency` (100 ms command delay + heavy camera noise), `dim` (half brightness), `shadow` (soft bands), `hard_shadow` (strong bands), `glare` (bright spot on the road), `no_markings` (no white dashes). Each runs on `oval`, `hairpin`, `chicane`.

## Results with the default config (60 s, seed 0)
Full table: [data/benchmark_default.csv](data/benchmark_default.csv). Summary of the 21 runs:
- **0 lane departures in all 21 runs.**
- Laps in 60 s: 5 on `oval`, 4 on `hairpin` / `chicane` in the ideal case; 3-4 in the harder scenarios (best-lap 11.1 s oval, 14.1 s hairpin, 14.4 s chicane).
- Mean lateral error 1.4-2.7 cm (lane is 45 cm wide); worst p95 6.7 cm (chicane with latency).
- Processing about 2 ms per frame (about 500 FPS); requirement is 25 FPS.

## How the benchmark improved the driver (found by running it)
| Finding | Fix |
|---------|-----|
| Glare spot on the road: all 3 tracks failed | Non-road patches completely enclosed by road are filled |
| Dim light: lane markings (grey instead of white) cut the road in pieces | Marking = any thin colorless stripe with road on both sides (no fixed brightness) |
| Chicane with latency and noise: marginal | Tuner picked gains and speeds that survive it |

## Tuning mechanism
`race.tune` is a random search over 10 control parameters (gains, look-ahead, speeds, slow-down factors). Trial 0 is the current config, so it can only improve. Score = distance driven in the simulator on all tracks, under ideal + latency + soft-shadow scenarios and two noise seeds, minus 50 m per lane departure. 30 trials x 20 s took about 15 minutes. Result (all trials: [data/tuning_trials.csv](data/tuning_trials.csv)): distance 343 m -> 346 m on the tuning set, but on an **unseen seed** and all scenarios the tuned parameters made 84 laps in total with 0 departures against 78 laps and 2 departures for the earlier hand-tuned set. They are now the default in `config.yaml`.

Caveat: this tunes to the simulator. On the real car re-run the tuner with the simulator set to the measured latency (`sim.cmd_delay_frames`) and servo/motor lag, then confirm on the car with a lowered `speed_max`.

## Calibration for real video
`race.calibrate` runs the detector on a clip and learns the lane-width slope and dark-road level; on simulator video it recovers the true slope (9.1 vs. guessed 9.0). Use it with a clip of the real track, then check `calibration_sample.png` (yellow line in the lane middle) and the lane-found rate (> 95 %).

## Known limits
- **Strong shadows** are the weakest case: shadowed floor is about as dark as the lit road, so the lane can be mistaken. They pass in the benchmark (3-4 laps, no departures on two seeds) but with the older parameters one run left the lane. If the real room has hard shadows, keep speed low and light the track evenly.
- Everything is measured on the simulator; no real FPV footage has been available yet, so the real-video part of the benchmark is untested on real footage.
- The tuned parameters match the simulator's physics (no tire slip).
