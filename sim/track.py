"""Closed tracks built from a few control points + a top-down floor texture."""
from dataclasses import dataclass

import cv2
import numpy as np

# Control points in meters (closed loop). Pick a name with FpvSim(track=...).
TRACKS = {
    "oval": [(-1.8, -0.9), (0, -1.1), (1.8, -0.9), (2.5, 0), (1.8, 0.9), (0, 1.1), (-1.8, 0.9), (-2.5, 0)],
    "hairpin": [(-2.4, -1.0), (0.0, -1.0), (2.2, -1.0), (2.8, -0.2), (2.0, 0.4), (0.5, 0.3),
                (-0.4, 0.6), (-0.8, 1.2), (-1.6, 1.7), (-2.6, 1.1), (-2.9, 0.0)],
    "chicane": [(-2.6, 0.0), (-1.6, -1.1), (-0.4, -0.4), (0.8, -1.2), (2.2, -1.0), (2.9, 0.0),
                (2.2, 1.1), (0.8, 0.5), (-0.4, 1.2), (-1.6, 1.0)],
}

ROAD = (58, 58, 58)      # BGR dark asphalt
FLOOR = (150, 160, 165)  # light grey-beige floor around the road
WHITE = (240, 240, 240)
RED = (40, 40, 210)
STEP = 0.01              # centerline sample spacing (m)


@dataclass
class Track:
    name: str
    center: np.ndarray       # (N, 2) world points, spacing STEP
    heading: np.ndarray      # (N,) tangent angle, radians
    curvature: np.ndarray    # (N,) signed 1/m, + = turning left
    length: float
    width: float
    texture: np.ndarray      # top-down BGR floor image
    origin: tuple            # world (x_min, y_max) of texture's top-left
    ppm: int

    def world_to_px(self, x, y):
        return (x - self.origin[0]) * self.ppm, (self.origin[1] - y) * self.ppm


def _catmull_rom(pts, per_seg=200):
    p = np.asarray(pts, float)
    n = len(p)
    out = []
    t = np.linspace(0, 1, per_seg, endpoint=False)[:, None]
    for i in range(n):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3))
    return np.vstack(out)


def _resample(poly, step):
    closed = np.vstack([poly, poly[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = int(s[-1] / step)
    grid = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(grid, s, closed[:, 0]), np.interp(grid, s, closed[:, 1])], 1), s[-1]


def build_track(name="oval", lane_width=0.45, ppm=200, markings=True) -> Track:
    if name not in TRACKS:
        raise ValueError(f"unknown track '{name}', choose from {list(TRACKS)}")
    center, length = _resample(_catmull_rom(TRACKS[name]), STEP)
    d = np.roll(center, -1, axis=0) - center
    heading = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    k = 10  # 0.1 m window for a stable curvature estimate
    dh = np.roll(heading, -k) - np.roll(heading, k)
    dh = (dh + np.pi) % (2 * np.pi) - np.pi
    curvature = dh / (2 * k * STEP)
    heading = np.arctan2(np.sin(heading), np.cos(heading))

    margin = 0.9
    x0, y0 = center.min(0) - margin
    x1, y1 = center.max(0) + margin
    origin = (x0, y1)
    tex = np.full((int((y1 - y0) * ppm), int((x1 - x0) * ppm), 3), FLOOR, np.uint8)
    track = Track(name, center, heading, curvature, length, lane_width, tex, origin, ppm)
    _paint(track, markings)
    return track


def _offset(track, idx, off):
    nx, ny = -np.sin(track.heading[idx]), np.cos(track.heading[idx])  # left normal
    return np.stack([track.center[idx, 0] + nx * off, track.center[idx, 1] + ny * off], 1)


def _px(track, pts):
    x, y = track.world_to_px(pts[:, 0], pts[:, 1])
    return np.round(np.stack([x, y], 1)).astype(np.int32)


def _paint(track, markings=True):
    tex, w, n = track.texture, track.width, len(track.center)
    idx = np.arange(n)
    left, right = _offset(track, idx, w / 2), _offset(track, idx, -w / 2)
    road = np.vstack([_px(track, left), _px(track, right)[::-1]])
    # fill the loop as ring: left polygon minus right polygon
    mask = np.zeros(tex.shape[:2], np.uint8)
    cv2.fillPoly(mask, [_px(track, left)], 255)
    inner = np.zeros_like(mask)
    cv2.fillPoly(inner, [_px(track, right)], 255)
    outer_is_left = cv2.countNonZero(mask) > cv2.countNonZero(inner)
    ring = cv2.subtract(mask, inner) if outer_is_left else cv2.subtract(inner, mask)
    tex[ring > 0] = ROAD

    # white dashed lines just inside both edges: 12 cm on / 12 cm off
    dash = int(0.12 / STEP)
    lw = max(2, int(0.03 * track.ppm))
    for side in ((+1, -1) if markings else ()):
        pts = _px(track, _offset(track, idx, side * (w / 2 - 0.04)))
        for a in range(0, n, 2 * dash):
            seg = pts[a:a + dash + 1]
            if len(seg) > 1:
                cv2.polylines(tex, [seg], False, WHITE, lw, cv2.LINE_AA)

    # red/white curbs on the outside of tight curves (radius < 0.9 m)
    block = 8
    cw = 0.05
    tight = np.abs(track.curvature) > 1 / 0.9
    for a in range(0, n - block, block):
        if not tight[a:a + block].all():
            continue
        side = -1 if track.curvature[a] > 0 else +1  # outside = opposite the turn direction
        ids = np.arange(a, a + block + 1) % n
        inner_edge = _px(track, _offset(track, ids, side * w / 2))
        outer_edge = _px(track, _offset(track, ids, side * (w / 2 + cw)))
        poly = np.vstack([inner_edge, outer_edge[::-1]])
        color = RED if (a // block) % 2 == 0 else WHITE
        cv2.fillPoly(tex, [poly], color)
