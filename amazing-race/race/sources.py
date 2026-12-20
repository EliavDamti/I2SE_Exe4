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
