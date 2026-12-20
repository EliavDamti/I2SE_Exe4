# Sprint 2 - Vision and real-time overlay (Gate A)

## What it does
`python -m race.run --video <file | camera index | stream URL>` reads FPV frames and, for every frame:

1. **Finds the road**: pixels that are dark, or white lane markings (bridged across the dashes). The "dark" level is found per frame (Otsu split between road and floor), so moderate lighting changes do not need re-tuning. Red/white curbs and the light floor are *not* road, so they act as the lane boundary.
2. **Measures the lane row by row**, from the bottom of the image up: start at the middle, take the road run that contains the previous row's center, record left edge, right edge.
3. **Rebuilds cut-off edges**: in tight curves one edge leaves the image. The lane width (in pixels) grows linearly below the horizon, so the hidden edge is rebuilt from the width learned on clean rows.
4. **Fits a smooth center line** (quadratic) through the row midpoints and draws it in **yellow**.
5. **Computes Wheel and Speed** (`race/control.py`, deliberately simple here; Sprint 3 turns it into the full control loop): aim at a point partway up the center line, steer in proportion to its sideways offset (>50 % = right), slow down when steering hard. If the lane is lost the speed decays to 0 (safety).
6. **Draws the HUD** (`Wheel: 55%`, `Speed: 60%`, steering dot) and **logs** the frame.

Each run folder `runs/<timestamp>/` contains `original.mp4`, `overlay.mp4` and `log.csv` with the exact header `time,frame,wheel,speed`; one CSV row per video frame at the video's own frame rate (`time = frame / fps`).

![overlay](img/overlay_hairpin.png)
(Simulator footage, hairpin track. Left-hand turns show Wheel < 50. The straight drop to the bottom edge is a guess for rows the camera cannot see.)

## Run it
```bash
cd amazing-race && pip install -r requirements.txt
python -m race.run --video recordings/samples/fpv.mp4            # your real FPV clip
python -m race.run --video 0 --show                              # live camera / phone stream, with a window
python -m sim --track hairpin && python -m race.run --video runs/sim_demo/hairpin.mp4    # without real footage
```
Tuning knobs (all in `configs/config.yaml`): `vision.horizon`, `vision.roi_top`, `vision.white_min`, `control.look_ahead`, `control.steer_gain`, speeds.

## Results (simulator footage; see "Not yet done" for real video)
`PYTHONPATH=. python3 scripts/eval_vision_sim.py` compares the detected center line with the true one projected into the image (640 px wide):

| Track | Lane lost (of 900 frames) | Median center error | Wheel correlation vs. ground-truth driver | Processing |
|-------|:--:|:--:|:--:|:--:|
| oval | 0 | 4.2 px | 0.90 | 1.6 ms/frame (~600 FPS) |
| hairpin | 0 | 4.3 px | 0.93 | 1.5 ms/frame |
| chicane | 6 | 8.9 px | 0.85 | 1.5 ms/frame |

Speed target (>= 25 FPS, <= 40 ms) is met by a wide margin. The 75th percentile error is 19-46 px: dominated by sharp-curve frames where the lane is cut off by the image edge.

## Not yet done / known limits
- **No real FPV footage was available**, so Gate A is demonstrated on simulator video only. Drop clips into `recordings/samples/`, run the command above, and tune `horizon`, `roi_top`, `white_min` (in config) if the real floor, road or lighting differ. This is the first thing to do when the clips arrive.
- Vision assumes a dark road with a lighter floor or curbs beside it. Shadows, glare and missing markings are handled only partially (the per-frame threshold and the memory of lane width); they are covered by tests and benchmarks in Sprint 4.
- Wheel/Speed here are a first, simple estimate; closed-loop tuning (PID, speed planning) is Sprint 3.
