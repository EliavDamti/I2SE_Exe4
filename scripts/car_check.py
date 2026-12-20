"""Bench check for the real car, run BEFORE driving autonomously (car lifted off the ground or in open space).

    python -m scripts.car_check steer            # sweep wheel 50 -> 0 -> 100 -> 50 (watch which way the wheels turn)
    python -m scripts.car_check speed            # step Speed 0 -> 10 -> 20 ... up to --max-speed, 1 s each
    python -m scripts.car_check keys             # live keyboard: A/D wheel, W/S speed +/-, X stop, Q quit (needs a display)
    add --dry-run to print the bytes instead of sending them.
"""
import argparse
import time

from race.car import UdpCar
from race.car.udp import build_packet

HZ = 20


class PrintSock:
    def sendto(self, data, addr):
        print(data.hex(" "), "->", addr)

    def close(self):
        pass


def hold(car, wheel, speed, seconds):
    for _ in range(int(seconds * HZ)):
        car.send(wheel, speed)
        time.sleep(1 / HZ)


def steer(car):
    for w in (50, 25, 0, 25, 50, 75, 100, 75, 50):
        print(f"wheel {w}")
        hold(car, w, 0, 1.0)


def speed(car, top):
    for s in range(0, int(top) + 1, 10):
        print(f"speed {s}")
        hold(car, 50, s, 1.0)


def keys(car):
    import cv2
    import numpy as np
    w, s = 50.0, 0.0
    win = np.zeros((80, 360, 3), np.uint8)
    while True:
        img = win.copy()
        cv2.putText(img, f"wheel {w:.0f}  speed {s:.0f}", (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.imshow("car check (A/D W/S X Q)", img)
        k = cv2.waitKey(int(1000 / HZ)) & 0xFF
        w = {ord("a"): w - 5, ord("d"): w + 5, ord("c"): 50}.get(k, w)
        s = {ord("w"): s + 5, ord("s"): s - 5, ord("x"): 0}.get(k, s)
        if k == ord("x"):
            w = 50
        if k in (ord("q"), 27):
            break
        w, s = min(100, max(0, w)), min(100, max(0, s))
        car.send(w, s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["steer", "speed", "keys"])
    ap.add_argument("--ip", default="172.16.11.1")
    ap.add_argument("--port", type=int, default=23458)
    ap.add_argument("--throttle-max", type=lambda x: int(x, 0), default=0x8A)
    ap.add_argument("--max-speed", type=float, default=30)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    car = UdpCar(a.ip, a.port, throttle_max=a.throttle_max, sock=PrintSock() if a.dry_run else None)
    with car:
        try:
            {"steer": steer, "speed": lambda c: speed(c, a.max_speed), "keys": keys}[a.mode](car)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
