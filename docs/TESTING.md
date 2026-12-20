# Testing strategy

Goal: be sure, before the car is on the floor, that (1) the numbers are right, (2) the whole chain works video -> commands -> files,
(3) odd conditions do not crash or fool it, (4) the hardware is ready. Run everything with `python -m pytest tests` (about 2 minutes).

## 1. Unit tests (fast, no video needed)

| What | Tests | File |
|------|-------|------|
| Perception math: road mask, thin marking vs wide curb, glare filling, lane-width rebuild when an edge is cut off | `test_wide_white_curb_is_not_road`, `test_thin_white_marking_inside_road_is_road`, `test_glare_spot_on_road_is_filled`, `test_road_cut_by_image_edge_is_rebuilt_from_lane_width` | `test_edge_cases.py` |
| Center line vs ground truth (< 3 % of image width) | `test_vision_center_line_matches_ground_truth` | `test_race.py` |
| Control clamping: Wheel and Speed always in 0-100, steering direction, slow in curves, accel limit, anti-windup, stop when lane lost | `test_controller_*`, `test_pid_integral_does_not_wind_up`, `test_speed_never_increases_faster_than_accel_limit` | `test_race.py`, `test_edge_cases.py` |
| CSV schema: exact header `time,frame,wheel,speed`, one row per frame, `time = frame/fps` for 15/24/30/60 FPS | `test_logger_csv_schema`, `test_csv_time_column_follows_video_frame_rate` | `test_race.py`, `test_tools.py` |
| Logger never overwrites an earlier run | `test_logger_never_overwrites_a_previous_run` | `test_race.py` |
| Overlay: yellow line and HUD are drawn | `test_overlay_draws_yellow_line_and_hud` | `test_race.py` |
| Config: shipped `config.yaml` equals the code defaults, typos are rejected | `test_config.py` | `test_config.py` |
| Simulator: shapes, clamping, determinism, drivable tracks, off-track detection | `test_sim.py` | `test_sim.py` |
| Benchmark metric math, tuner scoring, calibration | `test_metrics_row_math`, `test_tuner_*`, `test_video_benchmark_and_calibration` | `test_tools.py` |

## 2. Integration tests (end to end)
- `test_end_to_end_video_to_artifacts`: a video goes in; `original.mp4`, `overlay.mp4` and `log.csv` come out with the **same number of frames**, all commands in 0-100, processing < 40 ms/frame.
- `test_closed_loop.py`: the camera-only driver completes a lap in < 60 s with **zero lane departures** on all three tracks, both ideal and with 100 ms latency + heavy noise.
- `python -m race.benchmark` (below) is the full-system regression: run it after every change to vision or control.

## 3. Edge cases

| Case | How it is covered | Expectation |
|------|-------------------|-------------|
| Shadows | benchmark scenario `shadow` | no departures |
| Glare / reflections | scenario `glare`, unit test | no departures |
| Dim light | scenario `dim`, test with 0.55x brightness | no departures |
| Missing lane markings | scenario `no_markings` | no departures |
| Sharp hairpin / chicane | tracks `hairpin`, `chicane` (radius 0.3-0.4 m) | lap in lane |
| Command latency / noisy video | scenario `latency` (100 ms, noise 10) | no departures |
| Lane lost / blank, saturated or noisy frame | `test_uniform_frames_*`, `test_random_noise_*`, `test_blank_frame_*` | no crash; speed decays to 0 |
| Other video resolutions | `test_other_resolutions` | works at 160x90 ... 1280x720 |
| Dropped video | `VideoSource` ends the loop; `RunLogger.close()` always runs (try/finally) | outputs saved |

Not covered by automatic tests (needs the real car or real footage): real camera color/exposure, real motor and servo response, Wi-Fi/video latency, wheel slip. See the checklist below.

## 4. Benchmarks (what "good" means)
`python -m race.benchmark` prints, per track and scenario: laps, laps/min, best and mean lap, **lane departures**, mean and p95 lateral error (cm), % frames with lane lost, processing ms and FPS.
On real video: `python -m race.benchmark --video clip.mp4` reports lane-found %, steering jitter, mean speed, FPS.

| Metric | Pass | Target |
|--------|------|--------|
| Lane departures | 0 | 0 |
| Lap time | < 60 s | as small as possible |
| Lane found (real video) | > 90 % | > 98 % |
| Processing | < 40 ms/frame | < 10 ms |

## 5. Tuning and calibration loop (when the track or camera changes)
1. Record 30-60 s of FPV video while pushing the car by hand along the new track (`recordings/samples/`).
2. `python -m race.calibrate --video clip.mp4 --out configs/calibrated.yaml` and look at `calibration_sample.png` (yellow line should sit in the middle of the lane). Fix `horizon` / `roi_top` by hand if needed.
3. `python -m race.benchmark --video clip.mp4 --config configs/calibrated.yaml` (lane found should be > 95 %).
4. Tune control in simulation: `python -m race.tune --config configs/calibrated.yaml --out configs/tuned.yaml`, then `python -m race.benchmark --config configs/tuned.yaml`.
5. Lower `control.speed_max` for the first real runs; raise it step by step.

## 6. Pre-race hardware checklist
- [ ] Battery of car and controller charged; wheels spin freely; steering centered (adjust `control.steer_trim` if not).
- [ ] Camera clean, fixed, same angle as in the calibration clip; image not upside down.
- [ ] Video link works and has stable frame rate; note latency (move a hand in front of the camera and watch the screen).
- [ ] `python -m race.run --video <live source> --show` shows the yellow line in the middle of the lane at standstill.
- [ ] Wheel 0 / 50 / 100 and Speed 0 command check with the car on a stand (wheels off the floor).
- [ ] Stop test: cover the camera; the speed must fall to 0 within a second.
- [ ] Output folder has space; clocks fine; a first low-speed lap is recorded (`original.mp4`, `overlay.mp4`, `log.csv` all present).
- [ ] Track is lit evenly; no glare spots; markings visible; floor clear of objects.

## Sprint 5 additions
- `test_car.py`: Wheel/Speed clamping, non-finite values, stop on close, registry, UDP packet bytes and checksum.
- `test_live.py`: run timeout, Stop button, lost-video watchdog (Speed 0 when frames stop), stop on error.
- `test_web.py`: web start/stop in the simulator, double start refused, cross-site POST refused.
- Real hardware: use `scripts/car_check.py` and the checklist in [06-demo-results.md](06-demo-results.md).
