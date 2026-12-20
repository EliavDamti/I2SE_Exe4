# Sprint 5 - demo pack, checklist and results

## Demo pack (simulator, reproducible)
```bash
python -m scripts.demo_pack          # 60 s on every track -> runs/demo_<time>/<track>/{original.mp4,overlay.mp4,log.csv,metrics.json} + results.md
```
Results with the default config (seed 0, 60 s, zero human input):

| Track | Laps in 60 s | Best lap (s) | Lane departures | Mean lateral error (cm) | ms/frame |
|---|---|---|---|---|---|
| oval | 5 | 11.4 | 0 | 1.8 | 2.04 |
| hairpin | 4 | 14.5 | 0 | 1.4 | 1.89 |
| chicane | 4 | 14.7 | 0 | 1.8 | 1.89 |

## Real-car demo checklist
1. [ ] Car charged, powered on, camera on the roof; computer joined the car's WiFi.
2. [ ] `rtsp://172.16.11.1/live/ch00_1` shows live video in VLC.
3. [ ] `python -m scripts.car_check steer` - wheels turn left at Wheel 0 and right at 100 (else flip with `sim`/car mapping, tell the developer).
4. [ ] `python -m scripts.car_check speed --max-speed 30` - car moves forward, stops at the end. Raise `--throttle-max` in small steps until the speed is usable.
5. [ ] `python -m race.calibrate --video <clip of the real track> --out configs/calibrated.yaml`; yellow line in the lane middle, lane found > 95 %.
6. [ ] `python -m scripts.drive_real --seconds 20 --config configs/calibrated.yaml --dry-run` prints sane packets; then without `--dry-run` on a clear track, car in reach.
7. [ ] Lower `control.speed_max` first, raise it between runs. Per run keep the folder in `runs/real_<time>/` (the artifact trio).
8. [ ] One full lap in under 60 s: record the lap time below. Repeat for the structured set (1 min each, different start positions / lighting).
9. [ ] Phone page: `python -m web.app` then open `http://<computer-ip>:8765`, pick `real car`, Start / STOP.

Emergency: STOP button, Ctrl+C, closing the program, a frozen camera (> 0.5 s without a frame) or 60 s elapsed all set Speed 0.

## Real-car results (fill in after testing)
| Run | Date | Lighting | Laps | Best lap (s) | Departures | Notes |
|---|---|---|---|---|---|---|
| | | | | | | |

## Sim vs real (to complete)
Compare the table above with the real runs: command latency (video + WiFi), servo and motor lag, grip, speed range.
If the real car is late to react, set `sim.cmd_delay_frames` and the lag values to the measured numbers, re-run `python -m race.tune`, then confirm on the car with a lowered `speed_max`.
