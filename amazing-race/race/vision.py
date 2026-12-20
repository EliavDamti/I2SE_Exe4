"""Lane detection from a single FPV frame: road mask -> row scan -> lane center line."""
from dataclasses import dataclass, field

import cv2
import numpy as np

from .config import VisionConfig


@dataclass
class LaneResult:
    found: bool
    center: np.ndarray = field(default_factory=lambda: np.empty((0, 2)))  # (N,2) x,y in full-res pixels, bottom -> top
    left: np.ndarray = field(default_factory=lambda: np.empty((0, 2)))
    right: np.ndarray = field(default_factory=lambda: np.empty((0, 2)))
    frame_size: tuple = (0, 0)      # (w, h) of the full-res frame
    y_top: float = 0.0              # top and bottom image rows covered by the center line
    y_bottom: float = 0.0


class LaneDetector:
    def __init__(self, cfg: VisionConfig | None = None):
        self.cfg = cfg or VisionConfig()
        self._dark = float(self.cfg.dark_max)
        self._slope = self.cfg.lane_slope or None   # lane width (px) per pixel below the horizon; refined from clean rows

    # -- step 1: which pixels are road? ---------------------------------
    def road_mask(self, small):
        c = self.cfg
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        top = int(c.roi_top * gray.shape[0])
        if c.auto_threshold:
            px = gray[top:].ravel()
            px = px[px < 215]                       # leave out bright markings
            if px.size > 200:
                p5, p95 = np.percentile(px, (5, 95))
                if p95 - p5 > 40:                   # two distinct levels (road vs. floor): split them
                    t, _ = cv2.threshold(px.reshape(-1, 1).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    self._dark = 0.8 * self._dark + 0.2 * float(np.clip(t, 40, 160))
        dark = gray < self._dark
        light = (~dark & (hsv[..., 1] < c.white_sat_max)).astype(np.uint8)   # colorless and not dark: white, grey, floor
        # a lane marking is a thin light stripe with road on both sides; a wide light area (curb, floor) is not road
        k = c.marking_max_px
        d8 = dark.astype(np.uint8)
        right = cv2.dilate(d8, np.ones((1, k + 1), np.uint8), anchor=(0, 0))
        left = cv2.dilate(d8, np.ones((1, k + 1), np.uint8), anchor=(k, 0))
        marking = (light & right & left).astype(bool)
        mask = (dark | marking).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))   # bridge dashes
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))    # drop speckles
        mask[:top] = 0
        return self._fill_holes(mask.astype(bool)), top

    @staticmethod
    def _fill_holes(mask):
        """Non-road patches completely surrounded by road (a glare spot, a stain) are road."""
        n, labels = cv2.connectedComponents((~mask).astype(np.uint8), connectivity=4)
        edge = np.unique(np.concatenate([labels[0], labels[:-1, 0], labels[:-1, -1]]))   # touches top / left / right
        holes = ~np.isin(labels, edge) & ~mask
        return mask | holes

    # -- step 2: walk up the image, measure the lane in every row ---------
    def _scan(self, mask, top):
        c = self.cfg
        h, w = mask.shape
        rows = []                                   # (y, left, right)
        cx, missing = w // 2, 0
        for y in range(h - 1, top - 1, -1):
            r = mask[y]
            if not r[cx]:
                idx = np.flatnonzero(r[max(0, cx - c.max_jump_px):cx + c.max_jump_px + 1])
                if idx.size == 0:
                    missing += 1
                    if missing > c.max_missing_rows:
                        break
                    continue
                near = idx[np.argmin(np.abs(idx + max(0, cx - c.max_jump_px) - cx))]
                cx = near + max(0, cx - c.max_jump_px)
            gaps = np.flatnonzero(~r)
            k = np.searchsorted(gaps, cx)
            left = gaps[k - 1] + 1 if k > 0 else 0
            right = gaps[k] - 1 if k < gaps.size else w - 1
            if right - left + 1 < c.min_run_px:
                missing += 1
                if missing > c.max_missing_rows:
                    break
                continue
            missing = 0
            rows.append((y, left, right))
            cx = (left + right) // 2 if (left > 0 and right < w - 1) else cx
        return rows

    def _centers(self, rows, w, h):
        """Row midpoints. If a boundary is cut by the image edge, rebuild it from the lane width.

        The lane width in pixels grows linearly below the horizon: width = slope * (y - horizon).
        The slope is a property of the camera and the track, so it is learned from clean rows and remembered."""
        ys = np.array([r[0] for r in rows], float)
        L = np.array([r[1] for r in rows], float)
        R = np.array([r[2] for r in rows], float)
        full = (L > 0) & (R < w - 1)
        below = ys - self.cfg.horizon * h
        if full.sum() >= 6:
            cx_full = (L + R)[full] / 2
            if cx_full.std() < 0.15 * w:                       # nearly straight: width is not distorted by a bend
                s = float(np.median((R - L + 1)[full] / np.maximum(below[full], 1)))
                self._slope = s if self._slope is None else 0.9 * self._slope + 0.1 * s
        cx = np.where(full, (L + R) / 2, np.nan)
        if self._slope is not None:
            wid = np.clip(self._slope * below, 4, w)
            cx = np.where((L == 0) & (R < w - 1), R - wid / 2, cx)
            cx = np.where((R == w - 1) & (L > 0), L + wid / 2, cx)
        ok = ~np.isnan(cx)
        return ys[ok], cx[ok], L[ok], R[ok]

    # -- public ---------------------------------------------------------
    def detect(self, frame) -> LaneResult:
        c = self.cfg
        H, W = frame.shape[:2]
        scale = c.proc_width / W
        small = cv2.resize(frame, (c.proc_width, int(round(H * scale))), interpolation=cv2.INTER_AREA)
        mask, top = self.road_mask(small)
        rows = self._scan(mask, top)
        out = LaneResult(False, frame_size=(W, H))
        if len(rows) < c.min_rows:
            return out
        res = self._centers(rows, small.shape[1], small.shape[0])
        if len(res[0]) < c.min_rows:
            return out
        ys, cx, L, R = res
        deg = min(c.poly_degree, len(ys) - 1)
        coef = np.polyfit(ys, cx, deg)
        y_eval = np.linspace(ys.max(), ys.min(), 40)
        to_full = lambda x, y: np.stack([(x + 0.5) / scale, (y + 0.5) / scale], 1)
        out.found = True
        out.center = to_full(np.clip(np.polyval(coef, y_eval), 0, small.shape[1] - 1), y_eval)
        out.left = to_full(L, ys)
        out.right = to_full(R, ys)
        out.y_top, out.y_bottom = out.center[-1, 1], out.center[0, 1]
        return out
