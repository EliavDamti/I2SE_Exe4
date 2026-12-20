"""Turn a lane center line into Wheel and Speed (percentages). Sprint 3 will extend this into the full control loop."""
import numpy as np

from .config import ControlConfig
from .vision import LaneResult


class SimpleController:
    def __init__(self, cfg: ControlConfig | None = None):
        self.cfg = cfg or ControlConfig()
        self.wheel, self.speed = 50.0, 0.0

    def update(self, lane: LaneResult):
        c = self.cfg
        if lane.found:
            W = lane.frame_size[0]
            k = int(np.clip(c.look_ahead, 0, 1) * (len(lane.center) - 1))
            err = (lane.center[k, 0] - W / 2) / (W / 2)        # >0: the lane is to the right -> steer right
            target = 50 + 50 * c.steer_gain * err
            self.wheel = c.steer_smooth * self.wheel + (1 - c.steer_smooth) * float(np.clip(target, 0, 100))
            turn = abs(self.wheel - 50) / 50
            self.speed = c.speed_max - (c.speed_max - c.speed_min) * min(1.0, c.curve_slowdown * turn)
        else:
            self.speed *= c.lost_decay                          # no lane: keep heading, roll to a stop
            if self.speed < 5:
                self.speed = 0.0
        return float(np.clip(self.wheel, 0, 100)), float(np.clip(self.speed, 0, 100))
