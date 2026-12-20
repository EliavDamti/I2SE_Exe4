# Sprint 1 - Technical review and simulation

## 1. What we need from a simulator
The simulator is the stand-in for the real car until it arrives (Gate B). It must (a) look like the real low FPV view,
(b) accept the exact same `Wheel` / `Speed` percentages, (c) be fast and deterministic for benchmarks, (d) be easy for a non-CS student to run.

## 2. Options compared (1 = bad, 5 = good)

| Option | Visual match to a low FPV view | Control physics | Setup | KISS | Notes |
|--------|:--:|:--:|:--:|:--:|-------|
| **Custom Python ground-plane renderer (chosen)** | 4 | 4 | 5 | 5 | `pip install` only, runs on any laptop, we control track colors, camera height/angle, lag. |
| Donkey Car simulator (Unity) | 4 | 3 | 2 | 2 | Good low camera; big Unity download, gym/websocket glue, hard to change tracks. |
| AWS DeepRacer / Gazebo | 3 | 4 | 1 | 1 | ROS + Gazebo install; heavy, overkill for a lane-following class project. |
| CARLA / AirSim | 2 | 5 | 1 | 1 | GPU and tens of GB; road car view, not a toy car. |
| Webots / PyBullet | 3 | 4 | 3 | 3 | Possible, but photo-realistic floor + lane markings need extra asset work. |
| Gym `CarRacing-v0` | 1 | 3 | 4 | 4 | Top-down view; does not match FPV at all. |

## 3. Decision
**Build a lightweight custom simulator** (about 300 lines of Python, NumPy + OpenCV only).

Why: the vision code only needs *images that look like the road seen from 5 cm above the floor*. A flat floor and a
pinhole camera give that exactly with an inverse perspective map, and a kinematic bicycle model with servo and motor lag
is enough to make steering and speed behave like a small RC car. It needs no GPU, no big install, and it is easy to
extend (new tracks are a list of points). Downside: it is not photo-realistic (no shadows, glare); those cases are
covered by real video tests and the augmentations planned in Sprint 4.

## 4. How it works

```
track points --Catmull-Rom--> closed centerline --> top-down floor texture
                                                     (dark road, white dashed lines, red/white curbs on tight curves)
car state (x, y, yaw) + camera (height 5 cm, pitch 12 deg, FOV 100 deg)
        --> for each pixel, the floor point it sees (precomputed once)
        --> cv2.remap on the texture --> fog to horizon color, blur, noise --> FPV frame
```

Car model: kinematic bicycle (wheelbase 17 cm, max steer 30 deg, top speed 2 m/s). Commands are the real interface:
`wheel` 0-100 (50 straight, >50 right), `speed` 0-100 (no reverse). The steering angle lags the command (tau 0.1 s) and speed lags (tau 0.3 s).
All numbers are in `configs/config.yaml` (`sim:`); retune them when we measure the real car.

Ground truth returned by `step()` for benchmarks only (never used by the real driver): `laps`, `lap_times`, `off_track`,
`departures`, `lateral_error_m` (+ = left of center), `heading_error_rad`, `speed_mps`, `progress_m`. "Off track" means the car's reference point is more than half a lane width from the center line.

Three tracks: `oval` (12 m, gentle), `hairpin` (14.5 m, a hairpin and a long straight), `chicane` (14 m, S-bends). Minimum radius 0.3-0.55 m, lane 0.45 m.

![oval](img/sim_oval.png) ![hairpin](img/sim_hairpin.png) ![chicane](img/sim_chicane.png)

Top-down map of `hairpin` (for reference only, the driver never sees it):

![map](img/map_hairpin.png)

## 5. Setup and run

```bash
cd amazing-race
pip install -r requirements.txt
python -m sim --track oval            # oracle demo for 60 s -> runs/sim_demo/oval.mp4 + oval.png
python -m sim --track hairpin --show  # same, with a live window (needs a display)
python -m sim --track oval --manual   # drive it yourself: A/D steer, W/S speed, Q quit (to get a feel only)
python -m pytest tests                # simulator tests
```

Python usage (this is the interface Sprint 3 plugs the controller into):

```python
from sim import FpvSim
sim = FpvSim("oval")
frame = sim.reset()
frame, info = sim.step(wheel=55, speed=60)   # BGR image 640x360 + ground truth dict
```

The built-in demo driver is an **oracle** (pure pursuit on ground-truth positions). It exists only to prove the simulator
is drivable: it finishes laps in about 10 s (oval), 14 s (hairpin), 15.5 s (chicane) with zero departures. The real driver uses camera frames only.

## 6. Known gaps vs. the real car (to close when we see real footage / the car)
- Camera height, pitch, FOV, lens distortion, motion blur and color are estimates. Compare to real FPV clips and adjust `sim:` values.
- No shadows, glare, or tire slip. Track colors follow the brief (dark road, white dashes, red/white curbs).
- Real servo and motor latency, plus video-link delay, are unknown; measure in Sprint 5 and set `steer_tau_s`, `speed_tau_s` (and add a delay).
