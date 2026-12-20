"""Gate B regression: the camera-only driver must finish a lap in the lane on every track, also with latency and noise."""
import pytest

from race.config import ControlConfig, VisionConfig
from race.control import Controller
from race.drive_sim import drive
from race.vision import LaneDetector
from sim import TRACKS, FpvSim, SimConfig


@pytest.mark.parametrize("track", list(TRACKS))
@pytest.mark.parametrize("delay,noise", [(0, 4), (3, 10)], ids=["ideal", "100ms-latency+noise"])
def test_lap_under_60s_without_leaving_the_lane(track, delay, noise):
    cfg = SimConfig(width=320, height=180, px_per_m=100, cmd_delay_frames=delay, noise_sigma=noise)
    info = drive(FpvSim(track, cfg, seed=3), LaneDetector(VisionConfig()), Controller(ControlConfig(), cfg.fps), 45)
    assert info["laps"] >= 1 and info["lap_times"][0] < 60
    assert info["departures"] == 0
