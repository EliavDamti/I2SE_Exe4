from dataclasses import dataclass, fields
from pathlib import Path

import yaml


@dataclass
class VisionConfig:
    proc_width: int = 320            # frames are shrunk to this width for speed
    horizon: float = 0.34            # image row (fraction of height) where the floor meets the horizon
    lane_slope: float = 9.0          # starting guess: lane width in px per px below the horizon (learned online afterwards)
    roi_top: float = 0.40            # ignore the image above this fraction (sky / horizon)
    auto_threshold: bool = True      # find the dark-road level per frame (Otsu); False = use dark_max
    dark_max: int = 100              # gray level below which a pixel is road
    white_min: int = 190             # brightness above which low-saturation pixels count as lane marking
    white_sat_max: int = 60
    marking_max_px: int = 16         # white wider than ~2x this (in proc pixels) is a curb or wall, not a lane marking
    min_run_px: int = 6              # a road run narrower than this (in proc pixels) is ignored
    max_jump_px: int = 40            # how far the lane may shift between two rows
    max_missing_rows: int = 4        # stop scanning upward after this many rows without road
    min_rows: int = 8                # fewer valid rows than this = "lane not found"
    poly_degree: int = 2


@dataclass
class ControlConfig:
    # steering: PID on the sideways offset of the lane center (image width = +-1)
    near: float = 0.15               # where to measure the near offset: 0 = image bottom, 1 = horizon (of the visible lane)
    far: float = 0.55                # far offset (look-ahead)
    far_weight: float = 0.9          # steering error = far_weight*far + (1-far_weight)*near
    kp: float = 1.6
    ki: float = 0.05
    kd: float = 0.15
    i_limit: float = 0.3             # anti-windup: max |integral term| in error units
    steer_smooth: float = 0.3        # low-pass on the wheel output (0 = none, closer to 1 = slower)
    steer_trim: float = 0.0          # wheel offset in % if the real steering is not centered at 50
    # speed: fast on straights, slow in curves and when little road is visible
    speed_max: float = 60.0
    speed_min: float = 35.0
    curve_slowdown: float = 0.8      # how strongly the far offset reduces speed
    vis_slowdown: float = 0.6        # how strongly short visibility reduces speed
    accel_per_s: float = 60.0        # max speed increase per second (braking is immediate)
    lost_decay: float = 0.9          # speed multiplier per frame while the lane is lost (safety stop)


@dataclass
class RunConfig:
    fps: float = 30.0                # used only if the source does not report a frame rate
    output_dir: str = "runs"


def _load(cls, section, path):
    cfg = cls()
    if path and Path(path).exists():
        data = (yaml.safe_load(Path(path).read_text()) or {}).get(section, {})
        names = {f.name for f in fields(cls)}
        for k, v in data.items():
            if k not in names:
                raise ValueError(f"unknown option in '{section}': {k}")
            setattr(cfg, k, type(getattr(cfg, k))(v))
    return cfg


def load_vision(path=None):
    return _load(VisionConfig, "vision", path)


def load_control(path=None):
    return _load(ControlConfig, "control", path)


def load_run(path=None):
    return _load(RunConfig, "run", path)
