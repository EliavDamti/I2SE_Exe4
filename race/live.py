"""Live driving loop with safety: camera or simulator -> lane -> controller -> car, in a background thread.

Safety (FR-11): Speed is forced to 0 on Stop, when no new camera frame arrives for `video_timeout_s`, after
`max_run_s`, and on any error. The car is always closed (stop sent) when the run ends.
"""
from __future__ import annotations

import threading
import time

import cv2

from .car import CarInterface
from .config import SafetyConfig, load_control, load_safety, load_vision
from .control import Controller
from .logger import RunLogger
from .overlay import draw_overlay
from .vision import LaneDetector


class LiveDriver:
    def __init__(self, get_frame, car: CarInterface, cfg_path="configs/config.yaml", fps=30.0, size=(640, 360),
                 out_root="runs", name=None, safety: SafetyConfig | None = None, on_close=None):
        """get_frame() -> (frame or None, age_s). Frames are paced to `fps`."""
        self.get_frame, self.car, self.fps, self.size = get_frame, car, float(fps), size
        self.cfg_path, self.out_root, self.name = cfg_path, out_root, name
        self.safety = safety or load_safety(cfg_path)
        self.on_close = on_close
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        self.state = {"status": "idle", "wheel": 50.0, "speed": 0.0, "frames": 0, "seconds": 0.0, "dir": None,
                      "lane_found": False, "error": None}
        self._jpeg = None

    def start(self):
        if self._thread and self._thread.is_alive():
            raise RuntimeError("already running")
        self._stop.clear()
        self.state.update(status="running", frames=0, seconds=0.0, error=None)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self.state["status"] == "running":
            self.state["status"] = "stopping"

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive())

    def snapshot(self):
        with self._lock:
            return dict(self.state), self._jpeg

    def _set(self, **kw):
        with self._lock:
            self.state.update(kw)

    def _run(self):
        sf = self.safety
        det = LaneDetector(load_vision(self.cfg_path))
        ctl = Controller(load_control(self.cfg_path), self.fps)
        dt = 1.0 / self.fps
        hb = 1.0 / max(sf.heartbeat_hz, 1.0)
        status = "finished"
        log = RunLogger(self.out_root, self.fps, self.size, self.name)
        self._set(dir=str(log.dir))
        t_start = time.monotonic()
        next_t = t_start
        try:
            self.car.open()
            while not self._stop.is_set():
                now = time.monotonic()
                if sf.max_run_s and now - t_start >= sf.max_run_s:
                    break
                frame, age = self.get_frame()
                if frame is None or age > sf.video_timeout_s:
                    ctl.reset()
                    self.car.send(50, 0)
                    self._set(status="video lost - stopped", wheel=50.0, speed=0.0, seconds=now - t_start)
                    time.sleep(hb)
                    continue
                if frame.shape[1] != self.size[0] or frame.shape[0] != self.size[1]:
                    frame = cv2.resize(frame, self.size)
                lane = det.detect(frame)
                wheel, speed = ctl.update(lane)
                over = draw_overlay(frame, lane, wheel, speed)
                log.write(frame, over, wheel, speed)
                sent = self.car.send(wheel, speed)
                ok, buf = cv2.imencode(".jpg", over, [cv2.IMWRITE_JPEG_QUALITY, 70])
                with self._lock:
                    self.state.update(status="running", wheel=sent.wheel, speed=sent.speed, frames=log.frame,
                                      seconds=time.monotonic() - t_start, lane_found=bool(lane.found))
                    if ok:
                        self._jpeg = buf.tobytes()
                next_t += dt
                delay = next_t - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_t = time.monotonic()
            if self._stop.is_set():
                status = "stopped"
        except Exception as e:                       # any failure: stop the car, report it
            status = "error"
            self._set(error=f"{type(e).__name__}: {e}")
        finally:
            try:
                self.car.close()
            finally:
                log.close()
                if self.on_close:
                    self.on_close()
                self._set(status=status, wheel=50.0, speed=0.0)
