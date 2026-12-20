# The Amazing Race - autonomous FPV RC car (I2SE Ex4)

A computer drives a mini RC car **by itself**. It watches the car's FPV (first-person) camera, finds the middle of the lane,
and outputs two numbers every frame: **Wheel** and **Speed**. No human in the loop.

> Status: **Sprint 5 done in software (car interface, safety, web UI, demo pack); real-car laps still to be tested**. Roadmap: [docs/ROADMAP.md](docs/ROADMAP.md). Simulator: [docs/01-simulation.md](docs/01-simulation.md). Vision: [docs/02-vision-overlay.md](docs/02-vision-overlay.md). Control: [docs/03-control-sim.md](docs/03-control-sim.md). Benchmarks and tuning: [docs/04-benchmark-tuning.md](docs/04-benchmark-tuning.md). Car interface: [docs/05-car-interface.md](docs/05-car-interface.md). Demo pack, checklist, results: [docs/06-demo-results.md](docs/06-demo-results.md). Tests: [docs/TESTING.md](docs/TESTING.md).

## The problem

Given an FPV video feed, run a real-time control loop so the car completes as many laps as possible in **1 minute** without leaving the lane.
Minimum to pass: **one full lap in under 1 minute**. The track may change, so nothing may be hard-coded to one track.

| Signal | Range | Meaning |
|--------|-------|---------|
| `Wheel` | 0-100 % | 50 = straight, <50 = left, >50 = right (55 = slightly right) |
| `Speed` | 0-100 % | 0 = stop, 100 = full throttle. No reverse. |

## Scope

In scope: lane / center-line detection, steering and speed control, yellow center-line + `Wheel`/`Speed` HUD overlay,
CSV logging, an FPV simulation, benchmarks, tests, a phone-friendly web UI, driving the real car.

Out of scope: reverse driving, obstacles / other cars, learning-heavy approaches (deep nets, GPUs), multi-car racing.

## Gates before we get the real car

- **Gate A (Sprint 2):** real FPV video -> yellow center line + `Wheel`/`Speed` HUD, in real time.
- **Gate B (Sprint 3):** the same control loop drives a FPV simulation around a full lap.

## Tech stack (KISS)

- **Python 3.10+**, **OpenCV + NumPy** for vision, plain Python for control and simulation.
- Config in one **`config.yaml`** (PyYAML); tests with **pytest**.
- **Web UI** (small Flask or FastAPI page, opened from a smartphone browser) - required by the assignment ("simple web-based app").
- Simulation: lightweight custom FPV renderer in Python (chosen in Sprint 1, see docs/01-simulation.md).
- Car link (Sprint 5): decided once we see the car's controller (likely HTTP/UDP/serial/BLE).

## Repository layout

```
/
  race/         vision, control, HUD overlay, CSV logger (the actual driver)
  sim/          FPV car simulation
  web/          phone-friendly web UI
  configs/      config.yaml (all tunable numbers)
  docs/         SRS.md, ROADMAP.md, later TESTING.md, results
  tests/        pytest unit + integration tests
  recordings/   input videos (samples/ is for small clips)
  runs/         output of every run (git-ignored): one folder per run
```

Every run writes to `runs/<timestamp>/`: `original.mp4`, `overlay.mp4`, `log.csv` (`time,frame,wheel,speed`).

## Quick start

```bash
pip install -r requirements.txt
python -m sim --track oval       # simulator demo -> runs/sim_demo/oval.mp4
python -m race.benchmark --seconds 30                   # laps, departures, lateral error, FPS in 7 scenarios
python -m web.app                                        # phone page: start/stop, live overlay, Wheel/Speed (http://<ip>:8765)
python -m scripts.demo_pack                              # 1-min runs on all tracks with the artifact trio
python -m scripts.car_check steer                        # real car bench check (see docs/05)
python -m scripts.drive_real --seconds 60                # real car, autonomous, with watchdog
python -m race.tune --trials 30                          # auto-tune the controller in simulation
python -m race.drive_sim --track oval                   # autonomous 60 s run in the simulator -> runs/<time>_sim_oval/
python -m race.run --video recordings/samples/fpv.mp4   # yellow center line + Wheel/Speed -> runs/<time>/
```

## Team / demo overview

Demo flow: (1) show the overlay on real FPV footage, (2) show the sim lap, (3) live race: open the web page on a phone,
press Start, the car runs for 60 s, artifacts are saved. Team members: _to fill in_.

## Sprints

0 Setup & SRS - 1 Simulation - 2 Vision + overlay (Gate A) - 3 Control + sim (Gate B) - 4 Benchmarks & tests - 5 Real car & demo.
