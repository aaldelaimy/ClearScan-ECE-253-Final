"""Member 3: perspective correction (proposal Sec. 5.4).

Baselines
  * affine_correct      -- affine transform from 3 points (TL, TR, BL); cannot undo perspective
  * homography_correct  -- projective transform from 4 manually selected corners, p' ~ H p (Eq. 2)
Proposed modification
  * detect_corners / auto_correct -- grayscale -> smooth -> edges -> largest suitable
    four-sided contour -> ordered corners -> same homography. Falls back to manual corners
    (reported separately) if detection fails.
"""
from __future__ import annotations

import cv2
import numpy as np

from .shadow import to_gray


def order_corners(pts) -> np.ndarray:
    """Return corners as float32 [TL, TR, BR, BL]."""
    p = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    s = p.sum(1)
    d = np.diff(p, axis=1).ravel()  # y - x
    return np.array([p[np.argmin(s)], p[np.argmin(d)], p[np.argmax(s)], p[np.argmax(d)]],
                    dtype=np.float32)


def output_size(corners, aspect: float | None = None) -> tuple[int, int]:
    """(width, height) of the rectified page. Uses the longest opposite edges (no upscaling
    beyond what the photo contains). If ``aspect`` (h/w, e.g. 11/8.5) is given, the height
    is set from the width to enforce the physical page shape."""
    tl, tr, br, bl = order_corners(corners)
    w = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl))
    h = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr))
    if aspect:
        h = w * aspect
    return int(round(w)), int(round(h))


def _dst(w, h):
    return np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)


# --------------------------------------------------------------------------- baselines
def affine_correct(img, corners, aspect: float | None = None):
    """Affine baseline: maps TL, TR, BL to the rectangle; BR is implied (parallelogram)."""
    c = order_corners(corners)
    w, h = output_size(c, aspect)
    d = _dst(w, h)
    A = cv2.getAffineTransform(c[[0, 1, 3]], d[[0, 1, 3]])
    return cv2.warpAffine(img, A, (w, h), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))


def homography_correct(img, corners, aspect: float | None = None):
    c = order_corners(corners)
    w, h = output_size(c, aspect)
    H = cv2.getPerspectiveTransform(c, _dst(w, h))
    return cv2.warpPerspective(img, H, (w, h), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))


# --------------------------------------------------------------------------- proposed
def _page_like(quad, img_shape, min_area_frac) -> bool:
    """A plausible page: convex, large enough, opposite sides of similar length (a page seen
    at an angle shrinks one pair of sides, but not by more than ~2.5x) and a side ratio that
    a letter page can produce under perspective."""
    q = order_corners(quad)
    if not cv2.isContourConvex(q.reshape(-1, 1, 2)):
        return False
    if cv2.contourArea(q) < min_area_frac * img_shape[0] * img_shape[1]:
        return False
    side = [np.linalg.norm(q[(i + 1) % 4] - q[i]) for i in range(4)]
    if min(side) < 1:
        return False
    if max(side[0], side[2]) / min(side[0], side[2]) > 2.5 or max(side[1], side[3]) / min(side[1], side[3]) > 2.5:
        return False
    w, h = (side[0] + side[2]) / 2, (side[1] + side[3]) / 2
    r = max(w, h) / min(w, h)
    return 0.9 <= r <= 2.2


def _quads(small, blur, canny_lo, canny_hi, approx_eps):
    """Candidate four-sided outlines, largest first. Pass 1: Canny edges. Pass 2: the bright
    paper region (Otsu on the blurred image), which survives weak or broken page edges."""
    b = cv2.GaussianBlur(small, (blur | 1, blur | 1), 0)
    edges = cv2.dilate(cv2.Canny(b, canny_lo, canny_hi), np.ones((3, 3), np.uint8))
    _, paper = cv2.threshold(b, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    paper = cv2.morphologyEx(paper, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    for mask, mode in ((edges, cv2.RETR_LIST), (paper, cv2.RETR_EXTERNAL)):
        cnts, _ = cv2.findContours(mask, mode, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in sorted(cnts, key=lambda c: cv2.contourArea(cv2.convexHull(c)), reverse=True)[:15]:
            hull = cv2.convexHull(cnt)
            approx = cv2.approxPolyDP(hull, approx_eps * cv2.arcLength(hull, True), True)
            if len(approx) == 4:
                yield approx.reshape(4, 2).astype(np.float32)


def refine_corners(gray, corners, band: int = 12):
    """Sub-pixel refinement: for each page side, fit a straight line (cv2.fitLine, robust
    Huber loss) to the strongest-gradient edge pixels within +-band px of the coarse side,
    then intersect neighbouring lines. Falls back to the coarse corners if a fit is unstable."""
    c = order_corners(corners)
    g = cv2.GaussianBlur(to_gray(gray), (5, 5), 0)
    edges = cv2.Canny(g, 40, 120)
    H, W = g.shape
    lines = []
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        mask = np.zeros((H, W), np.uint8)
        # only the middle 80% of the side, so the other sides' edges near the corners are excluded
        p0, p1 = a + 0.1 * (b - a), a + 0.9 * (b - a)
        cv2.line(mask, tuple(int(v) for v in p0), tuple(int(v) for v in p1), 255, 2 * band + 1)
        ys, xs = np.nonzero(edges & mask)
        if len(xs) < 20:
            return c
        vx, vy, x0, y0 = cv2.fitLine(np.column_stack([xs, ys]).astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.array([x0, y0]), np.array([vx, vy])))
    out = []
    for i in range(4):  # corner i lies between side i-1 and side i
        (p, u), (q, v) = lines[i - 1], lines[i]
        A = np.array([u, -v]).T
        if abs(np.linalg.det(A)) < 1e-6:
            return c
        s = np.linalg.solve(A, q - p)
        out.append(p + s[0] * u)
    out = np.array(out, np.float32)
    if np.linalg.norm(out - c, axis=1).max() > 3 * band:  # refinement jumped away: keep coarse
        return c
    return order_corners(out)


def detect_corners(img, work_width: int = 800, min_area_frac: float = 0.05, blur: int = 5,
                   canny_lo: int = 50, canny_hi: int = 150, approx_eps: float = 0.02,
                   refine: bool = False):
    """Automatic corner detection (proposal Sec. 5.4): convert to grayscale, smooth, detect
    edges, and search for the largest suitable four-sided contour. "Suitable" = page-like
    (see _page_like). A second pass uses the bright paper region when the edge pass finds no
    page-like outline. Optional sub-pixel refinement (refine=True, line fits to the page edges)
    was tested on the tuning pages and is off by default because it did not lower CER there. Returns float32 [TL,TR,BR,BL] in input pixel coordinates,
    or None (the caller then uses manual corners).
    The image is downscaled to ``work_width`` for speed; corners are scaled back."""
    g = to_gray(img)
    H, W = g.shape
    s = work_width / W if W > work_width else 1.0
    small = cv2.resize(g, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else g
    for quad in _quads(small, blur, canny_lo, canny_hi, approx_eps):
        if _page_like(quad, small.shape, min_area_frac):
            c = order_corners(quad / s)
            return refine_corners(g, c) if refine else c
    return None


def auto_correct(img, manual_corners=None, aspect: float | None = None, **kw):
    """Proposed method. Returns (warped, corners, mode) with mode in {"auto","manual","failed"}.
    "manual" means detection failed and manual corners were used -> report separately."""
    c = detect_corners(img, **kw)
    if c is not None:
        return homography_correct(img, c, aspect), c, "auto"
    if manual_corners is not None:
        return homography_correct(img, manual_corners, aspect), order_corners(manual_corners), "manual"
    return img.copy(), None, "failed"


def corner_error(pred, true) -> float:
    """Mean Euclidean distance (pixels) between ordered predicted and true corners."""
    if pred is None:
        return float("nan")
    return float(np.linalg.norm(order_corners(pred) - order_corners(true), axis=1).mean())
