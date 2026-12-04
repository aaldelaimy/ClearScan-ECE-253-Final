"""Member 1: shadow / uneven-illumination removal and binarization (proposal Sec. 5.2).

Baselines
  * otsu               -- single global threshold [Otsu 1979]
  * adaptive_gaussian  -- local Gaussian-weighted mean threshold (cv2.adaptiveThreshold)
Proposed modification
  * normalized_adaptive -- estimate background B(x,y), normalize
        Ic = clip(I * m / (B + eps), 0, 255)          (Eq. 1)
    then apply adaptive Gaussian thresholding to Ic.
"""
from __future__ import annotations

import cv2
import numpy as np


def to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def _odd(k: int) -> int:
    k = int(round(k))
    return k if k % 2 == 1 else k + 1


# --------------------------------------------------------------------------- baselines
def otsu(gray: np.ndarray) -> np.ndarray:
    gray = to_gray(gray)
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return bw


def adaptive_gaussian(gray: np.ndarray, block: int = 31, C: float = 10) -> np.ndarray:
    gray = to_gray(gray)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY, _odd(block), C)


# --------------------------------------------------------------------------- proposed
def estimate_background(gray: np.ndarray, ksize: int = 51, method: str = "morph",
                        work_scale: float = 0.25) -> np.ndarray:
    """Estimate the paper brightness B(x, y).

    Proposal Sec. 5.2: "a large Gaussian filter or a morphological operation".
    method="morph":    grayscale closing (dilate then erode) removes dark text strokes
                       smaller than the kernel.
    method="gaussian": a large Gaussian blur (text slightly darkens B).

    The estimate is computed on a downscaled copy (``work_scale``) for speed and resized
    back; ``ksize`` is expressed in *full-resolution* pixels so tuned values transfer.
    """
    gray = to_gray(gray)
    h, w = gray.shape
    s = work_scale if min(h, w) * work_scale >= 64 else 1.0
    small = cv2.resize(gray, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    k = max(3, _odd(ksize * s))
    if method == "morph":
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    elif method == "gaussian":
        bg = cv2.GaussianBlur(small, (k, k), 0)
    else:
        raise ValueError(f"unknown background method {method!r}")
    return cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)


def normalize_illumination(gray: np.ndarray, ksize: int = 51, m: float = 230.0,
                           eps: float = 1.0, method: str = "morph") -> np.ndarray:
    """Eq. (1): Ic = clip(I * m / (B + eps), 0, 255). Returns uint8 grayscale."""
    gray = to_gray(gray)
    bg = estimate_background(gray, ksize, method).astype(np.float32)
    ic = gray.astype(np.float32) * m / (bg + eps)
    return np.clip(ic, 0, 255).astype(np.uint8)


def normalized_adaptive(gray: np.ndarray, ksize: int = 51, block: int = 31, C: float = 10,
                        m: float = 230.0, method: str = "morph", thresh: str = "adaptive") -> np.ndarray:
    """Eq. (1) normalization, then thresholding. After normalization the paper is close to a
    constant brightness m, so a single global (Otsu) threshold is also an option; which of the
    two is used is chosen on the tuning pages ("thresh")."""
    ic = normalize_illumination(gray, ksize, m, method=method)
    if thresh == "otsu":
        return otsu(ic)
    return adaptive_gaussian(ic, block, C)


METHODS = {
    "otsu": lambda g, p: otsu(g),
    "adaptive": lambda g, p: adaptive_gaussian(g, p.get("block", 31), p.get("C", 10)),
    "normalized_adaptive": lambda g, p: normalized_adaptive(
        g, p.get("ksize", 51), p.get("block", 31), p.get("C", 10),
        p.get("m", 230.0), p.get("bg_method", "morph"), p.get("thresh", "adaptive")),
}
