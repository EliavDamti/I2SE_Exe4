"""Fast lap check at low resolution: PYTHONPATH=. python3 scripts/quick_laps.py [seconds] [key=value ...]  (control overrides)"""
import sys

from race.config import ControlConfig, VisionConfig
from race.control import Controller
from race.drive_sim import drive, summary
from race.vision import LaneDetector
from sim import TRACKS, FpvSim, SimConfig

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60
over = {k: float(v) for k, v in (a.split("=") for a in sys.argv[2:])}
cfg = SimConfig(width=320, height=180, px_per_m=100)
for track in TRACKS:
    sim = FpvSim(track, cfg)
    info = drive(sim, LaneDetector(VisionConfig()), Controller(ControlConfig(**over), cfg.fps), seconds)
    print(track, summary(info, seconds))
