import time

import numpy as np

from race.car import RecordingCar, SimCar
from race.config import SafetyConfig
from race.live import LiveDriver
from sim import FpvSim


def _sim_driver(tmp_path, safety=None, car=None):
    car = car or SimCar(FpvSim("oval", seed=0))
    car.open()
    return LiveDriver(lambda: (car.frame, 0.0), car, fps=60, out_root=str(tmp_path), safety=safety), car


def test_run_stops_itself_and_leaves_car_stopped(tmp_path):
    d, car = _sim_driver(tmp_path, SafetyConfig(max_run_s=0.5))
    d.start()
    d.join(10)
    st, jpg = d.snapshot()
    assert st["status"] == "finished" and st["frames"] > 5 and jpg
    assert (car.last.wheel, car.last.speed) == (50.0, 0.0)
    assert (d.state["dir"] and (tmp_path / d.state["dir"].split("/")[-1] / "log.csv").exists())


def test_stop_button(tmp_path):
    d, _ = _sim_driver(tmp_path, SafetyConfig(max_run_s=0))
    d.start()
    time.sleep(0.4)
    d.stop()
    d.join(10)
    assert d.state["status"] == "stopped" and not d.running


def test_lost_video_watchdog_stops_the_car(tmp_path):
    car = RecordingCar()
    frame = np.zeros((360, 640, 3), np.uint8)
    age = {"v": 0.0}
    d = LiveDriver(lambda: (frame, age["v"]), car, fps=60, out_root=str(tmp_path),
                   safety=SafetyConfig(video_timeout_s=0.2, max_run_s=0))
    d.start()
    time.sleep(0.3)
    age["v"] = 5.0                                     # the camera froze
    time.sleep(0.4)
    assert "video lost" in d.state["status"]
    assert car.sent[-1].speed == 0.0 and car.sent[-1].wheel == 50.0
    d.stop()
    d.join(10)


def test_error_in_the_loop_stops_the_car(tmp_path):
    car = RecordingCar()

    def boom():
        raise RuntimeError("camera exploded")

    d = LiveDriver(boom, car, fps=60, out_root=str(tmp_path))
    d.start()
    d.join(10)
    assert d.state["status"] == "error" and "camera exploded" in d.state["error"]
    assert car.last.speed == 0.0
