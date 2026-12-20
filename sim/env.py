"""FPV simulator: step(wheel, speed) -> camera frame + ground-truth info."""
from collections import deque

import cv2
import numpy as np

from .camera import GroundCamera
from .config import SimConfig
from .track import build_track

WALL = np.array([200, 190, 185], np.float32)  # horizon / far-away color (BGR)


class FpvSim:
    """Wheel and speed are percentages (50 = straight, speed 0..100), exactly like the real car interface."""

    def __init__(self, track="oval", cfg: SimConfig | None = None, seed=0):
        self.cfg = cfg or SimConfig()
        self.track = build_track(track, self.cfg.lane_width_m, self.cfg.px_per_m, self.cfg.markings)
        self.cam = GroundCamera(self.cfg)
        self.rng = np.random.default_rng(seed)
        self.dt = 1.0 / self.cfg.fps
        self.reset()

    # -- state ---------------------------------------------------------
    def reset(self):
        c = self.track
        self.x, self.y = c.center[0]
        self.yaw = c.heading[0]
        self.v = 0.0
        self.steer = 0.0
        self._pending = deque([(50.0, 0.0)] * self.cfg.cmd_delay_frames)
        self.frame_idx = 0
        self.t = 0.0
        self.idx = 0
        self.cum_s = 0.0
        self.laps = 0
        self.lap_times = []
        self._lap_start = 0.0
        self.off_track = False
        self.departures = 0
        return self.render()

    def step(self, wheel, speed):
        cfg = self.cfg
        self._pending.append((float(np.clip(wheel, 0, 100)), float(np.clip(speed, 0, 100))))
        wheel, speed = self._pending.popleft()
        steer_cmd = np.radians((wheel - 50) / 50 * cfg.max_steer_deg)  # + = right
        v_cmd = speed / 100 * cfg.max_speed_mps
        h = self.dt / cfg.substeps
        for _ in range(cfg.substeps):
            self.steer += (steer_cmd - self.steer) * min(1, h / cfg.steer_tau_s)
            self.v += (v_cmd - self.v) * min(1, h / cfg.speed_tau_s)
            self.yaw -= self.v / cfg.wheelbase_m * np.tan(self.steer) * h  # right steer -> yaw decreases
            self.x += self.v * np.cos(self.yaw) * h
            self.y += self.v * np.sin(self.yaw) * h
        self.t += self.dt
        self.frame_idx += 1
        self._update_progress()
        return self.render(), self.info()

    # -- ground truth --------------------------------------------------
    def _update_progress(self):
        c, n = self.track.center, len(self.track.center)
        window = (self.idx + np.arange(-150, 151)) % n
        d = np.hypot(c[window, 0] - self.x, c[window, 1] - self.y)
        j = int(np.argmin(d))
        new_idx = int(window[j])
        delta = (new_idx - self.idx + n // 2) % n - n // 2
        self.cum_s += delta * 0.01
        self.idx = new_idx
        self.dist = float(d[j])
        was_off = self.off_track
        self.off_track = self.dist > self.track.width / 2
        if self.off_track and not was_off:
            self.departures += 1
        if self.cum_s >= (self.laps + 1) * self.track.length:
            self.laps += 1
            self.lap_times.append(self.t - self._lap_start)
            self._lap_start = self.t

    def info(self):
        c = self.track
        i = self.idx
        nx, ny = -np.sin(c.heading[i]), np.cos(c.heading[i])
        lateral = (self.x - c.center[i, 0]) * nx + (self.y - c.center[i, 1]) * ny  # + = left of center
        herr = (self.yaw - c.heading[i] + np.pi) % (2 * np.pi) - np.pi
        return {"time": self.t, "frame": self.frame_idx, "laps": self.laps, "lap_times": list(self.lap_times),
                "off_track": self.off_track, "departures": self.departures, "lateral_error_m": float(lateral),
                "heading_error_rad": float(herr), "speed_mps": self.v, "progress_m": self.cum_s}

    def center_in_image(self, n_ahead_m=3.0):
        """Ground-truth lane center projected into the camera image: (N,2) pixel x,y, nearest first. For benchmarks only."""
        c, cfg = self.track, self.cfg
        n = len(c.center)
        ids = (self.idx + np.arange(0, int(n_ahead_m / 0.01), 2)) % n
        d = c.center[ids] - [self.x, self.y]
        cy, sy = np.cos(self.yaw), np.sin(self.yaw)
        X = cy * d[:, 0] + sy * d[:, 1] - cfg.cam_forward_m
        Y = -sy * d[:, 0] + cy * d[:, 1]
        p, h = np.radians(cfg.cam_pitch_deg), cfg.cam_height_m
        A = X * np.cos(p) + h * np.sin(p)
        f = (cfg.width / 2) / np.tan(np.radians(cfg.hfov_deg) / 2)
        keep = A > 0.02
        u = cfg.width / 2 + f * (-Y / A)
        v = cfg.height / 2 + f * ((-X * np.sin(p) + h * np.cos(p)) / A)
        return np.stack([u, v], 1)[keep]

    # -- rendering -----------------------------------------------------
    def render(self):
        cam, tr = self.cam, self.track
        cy, sy = np.cos(self.yaw), np.sin(self.yaw)
        wx = self.x + cy * cam.X - sy * cam.Y
        wy = self.y + sy * cam.X + cy * cam.Y
        mx, my = tr.world_to_px(wx, wy)
        img = cv2.remap(tr.texture, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=(165, 160, 150)).astype(np.float32)
        fog = cam.fog[..., None]
        cfg = self.cfg
        if cfg.shadow_strength > 0:      # shadow bands are fixed on the floor, so they sweep past as the car drives
            band = ((wx * 0.8 + wy * 0.6) % 1.6) < 0.5
            img *= (1 - cfg.shadow_strength * band)[..., None]
        if cfg.glare_strength > 0:       # a soft bright spot on the floor ahead (ceiling light reflection)
            h, w = img.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w]
            blob = np.exp(-(((xx - 0.65 * w) / (0.18 * w)) ** 2 + ((yy - 0.75 * h) / (0.12 * h)) ** 2))
            img += (255 * cfg.glare_strength * blob)[..., None]
        img *= cfg.brightness
        img = img * (1 - fog) + WALL * cfg.brightness * fog
        img = cv2.GaussianBlur(img, (3, 3), 0)
        if self.cfg.noise_sigma > 0:
            img += self.rng.normal(0, self.cfg.noise_sigma, img.shape)
        return np.clip(img, 0, 255).astype(np.uint8)
