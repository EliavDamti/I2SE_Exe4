import cv2


class VideoSource:
    """A video file, a camera index (0, 1, ...) or a stream URL. Yields BGR frames."""

    def __init__(self, source, default_fps=30.0):
        self.cap = cv2.VideoCapture(int(source) if str(source).isdigit() else str(source))
        if not self.cap.isOpened():
            raise IOError(f"cannot open video source: {source}")
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.fps = fps if fps and fps > 1 else default_fps
        self.size = (int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))

    def __iter__(self):
        while True:
            ok, frame = self.cap.read()
            if not ok:
                return
            yield frame

    def close(self):
        self.cap.release()


class LatestFrame:
    """Reads a live stream in a background thread and keeps only the newest frame, so a slow loop never
    works on old video, and a frozen stream can be detected by the age of the last frame."""

    def __init__(self, source, default_fps=30.0):
        import threading
        import time
        self._time = time
        self.src = VideoSource(source, default_fps)
        self.fps, self.size = self.src.fps, self.src.size
        self._lock = threading.Lock()
        self._frame, self._stamp, self._stop = None, None, False
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()

    def _run(self):
        for frame in self.src:
            if self._stop:
                return
            with self._lock:
                self._frame, self._stamp = frame, self._time.monotonic()
            self._time.sleep(0)

    def get(self):
        """(frame, age in seconds) of the newest frame, or (None, inf) if none has arrived."""
        with self._lock:
            if self._frame is None:
                return None, float("inf")
            return self._frame, self._time.monotonic() - self._stamp

    def close(self):
        self._stop = True
        self._t.join(timeout=1)
        self.src.close()
