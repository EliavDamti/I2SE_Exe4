"""Drive the real car autonomously without the web page, with the same safety as the web UI.

    python -m scripts.drive_real --seconds 60            # camera rtsp://<ip>/live/ch00_1, UDP control
    python -m scripts.drive_real --dry-run               # same, but print packets instead of sending them
Output: runs/real_<time>/ with original.mp4, overlay.mp4, log.csv. Ctrl+C = stop. Lost video, timeout or error = Speed 0.
"""
import argparse
import time

from race.car import UdpCar
from race.config import load_run, load_safety
from race.live import LiveDriver
from race.sources import LatestFrame

from .car_check import PrintSock


def main():
    ap = argparse.ArgumentParser(prog="python -m scripts.drive_real")
    ap.add_argument("--ip", default="172.16.11.1")
    ap.add_argument("--port", type=int, default=23458)
    ap.add_argument("--video", default=None, help="camera URL (default rtsp://<ip>/live/ch00_1)")
    ap.add_argument("--throttle-max", type=lambda x: int(x, 0), default=0x8A)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--config", default="configs/config.yaml")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cam = LatestFrame(a.video or f"rtsp://{a.ip}/live/ch00_1", load_run(a.config).fps)
    safety = load_safety(a.config)
    safety.max_run_s = a.seconds
    car = UdpCar(a.ip, a.port, throttle_max=a.throttle_max, sock=PrintSock() if a.dry_run else None)
    d = LiveDriver(cam.get, car, a.config, cam.fps, cam.size, a.out, time.strftime("real_%Y%m%d_%H%M%S"), safety,
                   on_close=cam.close)
    d.start()
    try:
        while d.running:
            st, _ = d.snapshot()
            print(f"\r{st['status']:<22} t={st['seconds']:5.1f}s wheel={st['wheel']:5.1f} speed={st['speed']:5.1f}", end="")
            time.sleep(0.5)
    except KeyboardInterrupt:
        d.stop()
        d.join(5)
    print(f"\n{d.state['status']} -> {d.state['dir']}")


if __name__ == "__main__":
    main()
