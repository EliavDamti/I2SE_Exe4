import csv

import cv2
import numpy as np
import pytest

from race.config import ControlConfig
from race.control import SimpleController
from race.logger import RunLogger
from race.overlay import YELLOW, draw_overlay
from race.run import process
from race.vision import LaneDetector, LaneResult
from sim import FpvSim, SimConfig
from sim.__main__ import oracle

CFG = SimConfig(width=320, height=180, px_per_m=100)


def sim_frames(track="oval", n=120):
    sim = FpvSim(track, CFG)
    sim.reset()
    out = []
    for _ in range(n):
        frame, info = sim.step(*oracle(sim))
        out.append((frame, sim.center_in_image()))
    return out


def center_error(lane, gt):
    gt = gt[np.argsort(gt[:, 1])]
    errs = [abs(x - np.interp(y, gt[:, 1], gt[:, 0])) for x, y in lane.center[::4]
            if gt[0, 1] <= y <= gt[-1, 1] and y > 0.5 * CFG.height]
    return errs


def test_vision_center_line_matches_ground_truth():
    det, errs = LaneDetector(), []
    for frame, gt in sim_frames("oval", 200)[30:]:
        lane = det.detect(frame)
        assert lane.found
        errs += center_error(lane, gt)
    assert np.median(errs) < 0.03 * CFG.width           # median error below 3 % of the image width


def test_vision_survives_darker_lighting():
    det, errs = LaneDetector(), []
    for frame, gt in sim_frames("oval", 120)[30:]:
        lane = det.detect((frame * 0.55).astype(np.uint8))
        assert lane.found
        errs += center_error(lane, gt)
    assert np.median(errs) < 0.04 * CFG.width


def test_blank_frame_means_lane_lost():
    assert not LaneDetector().detect(np.full((180, 320, 3), 150, np.uint8)).found


def lane(x_far, found=True):
    c = np.stack([np.linspace(160, x_far, 10), np.linspace(170, 80, 10)], 1)
    return LaneResult(found, center=c, frame_size=(320, 180))


def test_controller_steers_toward_the_lane():
    right = SimpleController().update(lane(300))[0]
    left = SimpleController().update(lane(20))[0]
    straight = SimpleController().update(lane(160))[0]
    assert right > 55 > 45 > left and abs(straight - 50) < 1


def test_controller_clamps_and_slows_in_curves():
    c = SimpleController(ControlConfig(kp=50, steer_smooth=0))
    w, s = c.update(lane(319))
    assert w == 100 and 0 <= s <= 100
    fast, slow = SimpleController(), SimpleController()
    for _ in range(60):
        s_fast = fast.update(lane(160))[1]
        s_slow = slow.update(lane(300))[1]
    assert s_slow < s_fast


def test_controller_stops_when_lane_is_lost():
    c = SimpleController()
    c.update(lane(160))
    speeds = [c.update(LaneResult(False))[1] for _ in range(60)]
    assert speeds[-1] == 0.0 and speeds == sorted(speeds, reverse=True)


def test_overlay_draws_yellow_line_and_hud():
    frame = np.full((180, 320, 3), 60, np.uint8)
    img = draw_overlay(frame, lane(200), 55, 60)
    yellow = np.all(img == YELLOW, axis=2)
    assert yellow[50:].any() and not np.array_equal(img[:44], frame[:44])


def test_logger_csv_schema(tmp_path):
    fr = np.zeros((90, 160, 3), np.uint8)
    with RunLogger(tmp_path, fps=25, size=(160, 90), name="r") as log:
        for i in range(10):
            log.write(fr, fr, 50 + i, 40.0)
    rows = list(csv.reader(open(tmp_path / "r" / "log.csv")))
    assert rows[0] == ["time", "frame", "wheel", "speed"] and len(rows) == 11
    assert rows[3] == ["0.080", "2", "52.0", "40.0"]
    assert (tmp_path / "r" / "original.mp4").exists() and (tmp_path / "r" / "overlay.mp4").exists()


def test_end_to_end_video_to_artifacts(tmp_path):
    path = str(tmp_path / "in.mp4")
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 30, (320, 180))
    frames = sim_frames("hairpin", 90)
    for f, _ in frames:
        vw.write(f)
    vw.release()
    s = process(path, "configs/config.yaml", str(tmp_path), name="run")
    rows = list(csv.reader(open(s["dir"] / "log.csv")))[1:]
    n_over = int(cv2.VideoCapture(str(s["dir"] / "overlay.mp4")).get(cv2.CAP_PROP_FRAME_COUNT))
    assert s["frames"] == len(rows) == n_over == 90
    assert all(0 <= float(r[2]) <= 100 and 0 <= float(r[3]) <= 100 for r in rows)
    assert s["mean_ms"] < 40


def test_logger_never_overwrites_a_previous_run(tmp_path):
    a, b = RunLogger(tmp_path, size=(16, 16)), RunLogger(tmp_path, size=(16, 16))
    a.close(); b.close()
    assert a.dir != b.dir
