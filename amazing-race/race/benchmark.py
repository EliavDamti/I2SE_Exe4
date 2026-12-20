"""Benchmarks for the whole driver, in simulation and on real video.

python -m race.benchmark                                  # all tracks x default scenarios, 60 s each
python -m race.benchmark --tracks oval --scenarios ideal,latency --seconds 30
python -m race.benchmark --video recordings/samples/fpv.mp4   # real footage: lane-found rate, speed, jitter, FPS

Results are printed and saved to runs/bench_<time>/results.csv + results.json.
"""
import argparse
import csv
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from sim import TRACKS, FpvSim, SimConfig
from sim.config import load_sim_config

from .config import load_control, load_vision
from .control import Controller
from .drive_sim import drive
from .vision import LaneDetector

# name -> overrides of the simulator config. "ideal" is the plain simulator; the others are the edge cases of TESTING.md.
SCENARIOS = {
    "ideal": {},
    "latency": {"cmd_delay_frames": 3, "noise_sigma": 10},
    "dim": {"brightness": 0.5},
    "shadow": {"shadow_strength": 0.3},
    "hard_shadow": {"shadow_strength": 0.5},     # known weak spot: shadowed floor looks as dark as the road
    "glare": {"glare_strength": 0.7},
    "no_markings": {"markings": False},
}
COLUMNS = ["track", "scenario", "laps", "laps_per_min", "best_lap_s", "mean_lap_s", "departures",
           "lat_err_mean_cm", "lat_err_p95_cm", "lane_lost_pct", "proc_ms_mean", "proc_ms_p95", "proc_fps"]


def fast_sim_config(base: SimConfig, **over):
    """Benchmarks render at half resolution (the vision shrinks frames to 320 px anyway), which is ~4x faster."""
    cfg = SimConfig(**{**base.__dict__, "width": 320, "height": 180, "px_per_m": 100})
    for k, v in over.items():
        setattr(cfg, k, v)
    return cfg


def sim_benchmark(args):
    track, scenario, seconds, config_path, seed, full_res = args
    base = load_sim_config(config_path)
    cfg = base if full_res else fast_sim_config(base)
    for k, v in SCENARIOS[scenario].items():
        setattr(cfg, k, v)
    stats = {}
    info = drive(FpvSim(track, cfg, seed=seed), LaneDetector(load_vision(config_path)),
                 Controller(load_control(config_path), cfg.fps), seconds, stats=stats)
    return metrics_row(track, scenario, info, stats, seconds)


def metrics_row(track, scenario, info, stats, seconds):
    laps = info["lap_times"]
    ms = stats["ms"]
    return {"track": track, "scenario": scenario, "laps": info["laps"],
            "laps_per_min": round(info["laps"] * 60 / seconds, 2),
            "best_lap_s": round(min(laps), 2) if laps else None,
            "mean_lap_s": round(float(np.mean(laps)), 2) if laps else None,
            "departures": info["departures"],
            "lat_err_mean_cm": round(100 * float(stats["lateral"].mean()), 1),
            "lat_err_p95_cm": round(100 * float(np.percentile(stats["lateral"], 95)), 1),
            "lane_lost_pct": round(100 * stats["lost_frames"] / len(ms), 2),
            "proc_ms_mean": round(float(ms.mean()), 2), "proc_ms_p95": round(float(np.percentile(ms, 95)), 2),
            "proc_fps": round(1000 / float(ms.mean()))}


def video_benchmark(path, config_path):
    """Real footage has no ground truth, so we measure what we can: does the lane stay found, is steering calm, is it fast enough."""
    from .sources import VideoSource
    src = VideoSource(path)
    det, ctl = LaneDetector(load_vision(config_path)), Controller(load_control(config_path), src.fps)
    ms, found, wheels, speeds = [], 0, [], []
    for frame in src:
        t0 = time.perf_counter()
        lane = det.detect(frame)
        w, s = ctl.update(lane)
        ms.append((time.perf_counter() - t0) * 1000)
        found += lane.found
        wheels.append(w)
        speeds.append(s)
    src.close()
    ms, wheels = np.array(ms), np.array(wheels)
    return {"video": str(path), "frames": len(ms), "lane_found_pct": round(100 * found / len(ms), 1),
            "wheel_jitter_pct_per_frame": round(float(np.abs(np.diff(wheels)).mean()), 2),
            "mean_speed_pct": round(float(np.mean(speeds)), 1), "proc_ms_mean": round(float(ms.mean()), 2),
            "proc_ms_p95": round(float(np.percentile(ms, 95)), 2), "proc_fps": round(1000 / float(ms.mean()))}


def print_table(rows, cols):
    widths = [max(len(c), *(len(str(r[c])) for r in rows)) for c in cols]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    for r in rows:
        print("  ".join(str(r[c]).ljust(w) for c, w in zip(cols, widths)))


def main():
    ap = argparse.ArgumentParser(prog="python -m race.benchmark")
    ap.add_argument("--tracks", default=",".join(TRACKS))
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--config", default="configs/config.yaml")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--full-res", action="store_true", help="render at the config resolution (slower)")
    ap.add_argument("--video", help="benchmark on a real FPV video instead of the simulator")
    ap.add_argument("--out", default="runs")
    a = ap.parse_args()

    out = Path(a.out) / time.strftime("bench_%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    if a.video:
        res = video_benchmark(a.video, a.config)
        print(json.dumps(res, indent=2))
        (out / "results.json").write_text(json.dumps(res, indent=2))
        return
    jobs = [(t, s, a.seconds, a.config, a.seed, a.full_res) for s in a.scenarios.split(",") for t in a.tracks.split(",")]
    with Pool() as pool:
        rows = pool.map(sim_benchmark, jobs)
    print_table(rows, COLUMNS)
    with open(out / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    (out / "results.json").write_text(json.dumps(rows, indent=2))
    clean = all(r["departures"] == 0 for r in rows)
    print(f"\nlane departures: {'none' if clean else 'YES - see table'} | saved to {out}")


if __name__ == "__main__":
    main()
