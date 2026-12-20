"""Edge cases from TESTING.md: bad frames, curbs, glare, lost markings, hairpins."""
import numpy as np
import pytest

from race.config import ControlConfig
from race.control import Controller
from race.vision import LaneDetector, LaneResult


@pytest.mark.parametrize("value", [0, 128, 255])
def test_uniform_frames_do_not_crash_and_are_lane_lost_or_valid(value):
    det, ctl = LaneDetector(), Controller()
    lane = det.detect(np.full((180, 320, 3), value, np.uint8))
    wheel, speed = ctl.update(lane)
    assert 0 <= wheel <= 100 and 0 <= speed <= 100


def test_random_noise_frame_does_not_crash():
    rng = np.random.default_rng(0)
    lane = LaneDetector().detect(rng.integers(0, 255, (180, 320, 3), dtype=np.uint8))
    assert isinstance(lane.found, bool)


@pytest.mark.parametrize("size", [(90, 160), (360, 640), (720, 1280)])
def test_other_resolutions(size):
    frame = np.full((*size, 3), 150, np.uint8)
    frame[int(0.5 * size[0]):, int(0.3 * size[1]):int(0.7 * size[1])] = 50      # a plain dark road
    lane = LaneDetector().detect(frame)
    assert lane.found and abs(lane.center[:, 0].mean() - size[1] / 2) < 0.05 * size[1]


def road_frame(extra=None):
    f = np.full((180, 320, 3), (150, 160, 165), np.uint8)
    f[90:, 60:260] = 55
    if extra:
        extra(f)
    return f


def test_wide_white_curb_is_not_road():
    def curb(f):
        f[90:, 260:320] = 245        # white block to the right of the road
    lane = LaneDetector().detect(road_frame(curb))
    assert lane.found and lane.center[:, 0].mean() < 170


def test_thin_white_marking_inside_road_is_road():
    def dash(f):
        f[100:180, 150:158] = 245    # a white dash in the middle of the lane
    lane = LaneDetector().detect(road_frame(dash))
    clean = LaneDetector().detect(road_frame())
    assert lane.found and abs(lane.center[:, 0].mean() - clean.center[:, 0].mean()) < 6


def test_glare_spot_on_road_is_filled():
    def glare(f):
        f[120:150, 120:200] = 250
    lane = LaneDetector().detect(road_frame(glare))
    assert lane.found and abs(lane.center[:, 0].mean() - 160) < 8


def test_road_cut_by_image_edge_is_rebuilt_from_lane_width():
    det = LaneDetector()
    for _ in range(3):
        det.detect(road_frame())                      # learn the lane width on a clean frame
    f = np.full((180, 320, 3), (150, 160, 165), np.uint8)
    f[90:, 150:] = 55                                 # the road continues beyond the right image edge
    lane = det.detect(f)
    assert lane.found and lane.center[:, 0].mean() > 190


def test_pid_integral_does_not_wind_up():
    c = Controller(ControlConfig())
    lane = LaneResult(True, center=np.stack([np.full(10, 300.0), np.linspace(170, 80, 10)], 1), frame_size=(320, 180),
                      y_top=80, y_bottom=170)
    for _ in range(600):
        c.update(lane)
    assert abs(c.cfg.ki * c._i) <= c.cfg.i_limit + 1e-9


def test_speed_never_increases_faster_than_accel_limit():
    c = Controller(ControlConfig(), fps=30)
    lane = LaneResult(True, center=np.stack([np.full(10, 160.0), np.linspace(170, 60, 10)], 1), frame_size=(320, 180),
                      y_top=60, y_bottom=170)
    prev = 0.0
    for _ in range(40):
        _, s = c.update(lane)
        assert s - prev <= c.cfg.accel_per_s / 30 + 1e-6
        prev = s
