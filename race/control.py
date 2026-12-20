"""Autonomous control: lane center line -> Wheel and Speed (percentages). No human input anywhere.

Steering is a PID loop on the lane-center offset a little ahead of the car (a mix of a near and a far point, which
gives both position and heading correction). Speed is adaptive: it drops when the far offset is large (a curve is
coming) or when little road is visible (sharp corner), and rises smoothly on straights.
"""
import numpy as np

from .config import ControlConfig
from .vision import LaneResult


class Controller:
    def __init__(self, cfg: ControlConfig | None = None, fps: float = 30.0):
        self.cfg = cfg or ControlConfig()
        self.dt = 1.0 / fps
        self.reset()

    def reset(self):
        self.wheel, self.speed = 50.0, 0.0
        self._i = 0.0
        self._prev_e = None
        self._d = 0.0

    def _offsets(self, lane: LaneResult):
        c = self.cfg
        n = len(lane.center) - 1
        half = lane.frame_size[0] / 2
        near = (lane.center[int(c.near * n), 0] - half) / half
        far = (lane.center[int(c.far * n), 0] - half) / half
        return near, far

    def update(self, lane: LaneResult):
        c = self.cfg
        if not lane.found:
            self.speed *= c.lost_decay                          # keep the last steering, roll to a stop
            if self.speed < 5:
                self.speed = 0.0
            self._prev_e = None
            return float(np.clip(self.wheel, 0, 100)), float(self.speed)

        near, far = self._offsets(lane)
        e = c.far_weight * far + (1 - c.far_weight) * near      # >0: lane center is to the right -> steer right
        self._i = float(np.clip(self._i + e * self.dt, -c.i_limit / max(c.ki, 1e-9), c.i_limit / max(c.ki, 1e-9)))
        if self._prev_e is not None:
            self._d = 0.5 * self._d + 0.5 * (e - self._prev_e) / self.dt
        self._prev_e = e
        u = c.kp * e + c.ki * self._i + c.kd * self._d
        target = float(np.clip(50 + c.steer_trim + 50 * u, 0, 100))
        self.wheel = c.steer_smooth * self.wheel + (1 - c.steer_smooth) * target

        h = lane.frame_size[1]
        visible = np.clip((lane.y_bottom - lane.y_top) / (0.45 * h), 0, 1)   # 1 = long clear view of the road
        factor = 1 - c.curve_slowdown * min(abs(far), 1) - c.vis_slowdown * (1 - visible)
        want = c.speed_min + (c.speed_max - c.speed_min) * float(np.clip(factor, 0, 1))
        if want < self.speed:
            self.speed = want
        else:
            self.speed = min(want, self.speed + c.accel_per_s * self.dt)
        return float(np.clip(self.wheel, 0, 100)), float(np.clip(self.speed, 0, 100))


SimpleController = Controller
