# Sprint 3 - Autonomous control loop and simulation (Gate B)

## The loop (no human input anywhere)
```
simulator frame --> LaneDetector (race/vision.py) --> Controller (race/control.py) --> Wheel %, Speed % --> simulator
                                         \--> overlay.mp4 / original.mp4 / log.csv  (RunLogger)
```
The driver only ever sees the camera image. Ground truth (lap count, lane departures) is read from the simulator **after** the fact for scoring.

**Steering** is a PID loop on the sideways offset of the yellow center line, measured at a near point (10 %) and a far point (90 % weight) of the visible lane; the far point gives anticipation, the near point position. Output is smoothed and clamped to 0-100 %; `ki` has anti-windup; `steer_trim` cancels a steering that is not centered at 50 % on the real car.

**Speed** is adaptive: it falls when the far offset is large (curve ahead) or little road is visible (sharp corner) and rises at most `accel_per_s` per second on straights; braking is immediate. If the lane is lost, speed decays to 0 (safety).

## Run
```bash
cd amazing-race
python -m race.drive_sim --track oval        # also: hairpin, chicane; add --show for a live window
python -m pytest tests                       # includes closed-loop lap tests (about 1 minute)
PYTHONPATH=. python3 scripts/quick_laps.py 60 speed_max=80    # fast low-res experiment with config overrides
```
Each run writes `runs/<time>_sim_<track>/` with `original.mp4` (what the car sees), `overlay.mp4`, `log.csv` (`time,frame,wheel,speed`, 1800 rows for 60 s at 30 FPS) and `metrics.json`.

## Results (default config, 60 s, 640x360, zero lane departures)

| Track | Laps in 60 s | Lap time (steady) |
|-------|:--:|:--:|
| oval | 4 | 11.9 s |
| hairpin | 4 | 14.5 s |
| chicane | 4 | 14.5 s |

Every run: original video, overlay video and CSV have the same 1800 frames. Stress test (tests): the same settings also finish a lap in the lane with **100 ms command latency and 2.5x more camera noise** on all three tracks.

![chicane run](img/closed_loop_chicane.png)

## Tuning notes (what the experiments showed)
- Two real bugs were found by driving closed-loop: (1) a first frame with a cut-off lane could not be measured, fixed with a lane-width starting guess (`vision.lane_slope`); (2) large white curbs were mistaken for lane markings and treated as road, fixed by accepting only *thin* white with road on both sides (`vision.marking_max_px`).
- In an ideal simulator the car can run at `speed_max` 100 % without leaving the lane (about 15 % faster laps), but with 100 ms latency plus noise that fails. The default `speed_max: 60` is the fastest setting that kept all tracks clean under the stress test. **Latency is the main limit on speed**; measure it on the real car (Sprint 5) and re-tune. Raise `speed_max` on a good link.
- Higher `kp` (2.2+) oscillates under latency; `far_weight` 0.9 (mostly look-ahead) was the most stable.

## Limits
- Simulator physics has no tire slip, so real cars will need lower speed or smoother steering. Parameters that depend on the real car: `sim.cmd_delay_frames`, `sim.steer_tau_s`, `sim.speed_tau_s`, `control.speed_max`, `control.steer_trim`.
- Still no real FPV footage in the repo, so the vision thresholds are tuned on the simulator's look only.
