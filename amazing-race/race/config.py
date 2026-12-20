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
    min_run_px: int = 6              # a road run narrower than this (in proc pixels) is ignored
    max_jump_px: int = 40            # how far the lane may shift between two rows
    max_missing_rows: int = 4        # stop scanning upward after this many rows without road
    min_rows: int = 8                # fewer valid rows than this = "lane not found"
    poly_degree: int = 2


@dataclass
class ControlConfig:
    look_ahead: float = 0.45         # where to aim: 0 = bottom of image, 1 = horizon (fraction of the road region)
    steer_gain: float = 1.6          # wheel change per unit of normalized lateral error
    steer_smooth: float = 0.5        # 0 = no smoothing, closer to 1 = more smoothing
    speed_max: float = 70.0
    speed_min: float = 30.0
    curve_slowdown: float = 1.5      # how strongly steering reduces speed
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
