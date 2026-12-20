import math

import pytest

from race.car import CarInterface, NullCar, RecordingCar, SimCar, make_car, register_car
from sim import FpvSim


def test_commands_are_clamped_to_0_100():
    car = RecordingCar()
    car.send(-20, 250)
    car.send(37.5, 12)
    assert [(c.wheel, c.speed) for c in car.sent] == [(0.0, 100.0), (37.5, 12.0)]


def test_non_finite_wheel_becomes_straight():
    car = RecordingCar()
    assert car.send(math.nan, 40).wheel == 50.0


def test_nan_speed_stops():
    car = RecordingCar()
    assert car.send(70, math.nan).speed == 0.0


def test_close_sends_stop_once_and_blocks_further_sends():
    car = RecordingCar()
    with car:
        car.send(80, 60)
    assert (car.sent[-1].wheel, car.sent[-1].speed) == (50.0, 0.0)
    n = len(car.sent)
    car.close()
    assert len(car.sent) == n
    with pytest.raises(RuntimeError):
        car.send(50, 10)


def test_close_without_use_sends_nothing():
    car = RecordingCar()
    car.close()
    assert car.sent == []


def test_factory_and_custom_registration():
    assert isinstance(make_car("null"), NullCar)
    with pytest.raises(ValueError):
        make_car("nope")

    class Fake(CarInterface):
        def _transmit(self, cmd):
            self.got = cmd

    register_car("fake", Fake)
    c = make_car("fake")
    c.send(10, 20)
    assert c.got.wheel == 10


def test_sim_car_steps_the_simulator():
    car = SimCar(FpvSim("oval", seed=0))
    car.open()
    f0 = car.frame
    car.send(50, 60)
    assert car.frame.shape == f0.shape and car.info["progress_m"] >= 0


def test_video_run_sends_every_command_then_stops(tmp_path):
    from race.run import process
    import glob
    clips = glob.glob("recordings/samples/*.mp4")
    if not clips:
        pytest.skip("no sample clip")
    car = RecordingCar()
    stats = process(clips[0], "configs/config.yaml", str(tmp_path), max_frames=10, car=car)
    assert len(car.sent) == stats["frames"] + 1
    assert car.sent[-1].speed == 0.0
