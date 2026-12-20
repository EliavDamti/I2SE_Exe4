"""Pinhole camera low over the floor: maps every image pixel to a point on the ground (computed once)."""
import numpy as np


class GroundCamera:
    def __init__(self, cfg):
        W, H = cfg.width, cfg.height
        f = (W / 2) / np.tan(np.radians(cfg.hfov_deg) / 2)
        u, v = np.meshgrid(np.arange(W), np.arange(H))
        dx, dy = (u - W / 2 + 0.5) / f, (v - H / 2 + 0.5) / f
        p = np.radians(cfg.cam_pitch_deg)
        # car frame: X forward, Y left, Z up. Optical axis tilted down by pitch.
        ray_x = np.cos(p) - dy * np.sin(p)
        ray_y = -dx
        ray_z = -np.sin(p) - dy * np.cos(p)
        hit = ray_z < -1e-6
        t = np.where(hit, cfg.cam_height_m / np.where(hit, -ray_z, 1), 0)
        self.X = cfg.cam_forward_m + t * ray_x
        self.Y = t * ray_y
        dist = np.hypot(self.X, self.Y)
        self.ground = hit & (dist < cfg.view_range_m * 1.3)
        # fade to horizon color with distance (0 near, 1 far)
        self.fog = np.clip((dist - cfg.view_range_m * 0.5) / (cfg.view_range_m * 0.8), 0, 1)
        self.fog[~self.ground] = 1.0
