from dataclasses import dataclass, fields
from pathlib import Path

import yaml


@dataclass
class SimConfig:
    """All simulator numbers in one place (meters, seconds, degrees). Override via configs/config.yaml -> `sim:`."""

    # camera: low, tilted slightly down, like a mini FPV car
    width: int = 640
    height: int = 360
    hfov_deg: float = 100.0
    cam_height_m: float = 0.05
    cam_pitch_deg: float = 12.0
    cam_forward_m: float = 0.08      # camera position ahead of the rear axle
    view_range_m: float = 3.0        # beyond this the floor fades into the horizon color
    noise_sigma: float = 4.0         # sensor noise (0 = off)
    brightness: float = 1.0          # global light level (0.5 = dim room)
    shadow_strength: float = 0.0     # 0..1: dark diagonal shadow bands lying on the floor
    glare_strength: float = 0.0      # 0..1: bright light reflection blob on the floor
    markings: bool = True            # False = no white dashes (curbs stay)
    # car (kinematic bicycle with actuator lag)
    wheelbase_m: float = 0.17
    max_steer_deg: float = 30.0
    max_speed_mps: float = 2.0
    steer_tau_s: float = 0.10        # servo lag
    speed_tau_s: float = 0.30        # motor lag
    # track
    lane_width_m: float = 0.45
    px_per_m: int = 200              # resolution of the floor texture
    fps: int = 30
    cmd_delay_frames: int = 0        # latency between a command and the car acting on it (video link + radio)
    substeps: int = 3                # physics steps per rendered frame


def load_sim_config(path=None) -> SimConfig:
    cfg = SimConfig()
    if path and Path(path).exists():
        data = (yaml.safe_load(Path(path).read_text()) or {}).get("sim", {})
        names = {f.name for f in fields(SimConfig)}
        for k, v in data.items():
            if k not in names:
                raise ValueError(f"unknown sim option: {k}")
            setattr(cfg, k, type(getattr(cfg, k))(v))
    return cfg
