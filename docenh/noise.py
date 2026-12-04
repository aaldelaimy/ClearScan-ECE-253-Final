"""Member 2: low-light sensor noise reduction (proposal Sec. 3.2, 5.3).

Baselines
  * gaussian -- Gaussian filter with a fixed kernel
  * nlm      -- Non-Local Means [Buades et al. 2005] with a fixed filtering strength h
Proposed modification
  * adaptive_nlm -- estimate how noisy the image is from local pixel variation in relatively
                    flat paper regions (avoiding text and shadows), then choose a weaker or
                    stronger NLM setting from a small number of strength values.
Simulation (supplement only, labeled as simulation)
  * simulate_poisson_gaussian -- signal-dependent Poisson shot noise + Gaussian read noise.
"""
from __future__ import annotations

import cv2
import numpy as np

from .shadow import to_gray

# The small number of NLM strengths the adaptive method chooses between.
H_LEVELS = (3, 4, 6, 8, 10, 12, 15, 21, 28)


# --------------------------------------------------------------------------- baselines
def gaussian_denoise(gray: np.ndarray, ksize: int = 5) -> np.ndarray:
    k = int(ksize) | 1
    return cv2.GaussianBlur(to_gray(gray), (k, k), 0)


def nlm_denoise(gray: np.ndarray, h: float = 10, template: int = 7, search: int = 21) -> np.ndarray:
    return cv2.fastNlMeansDenoising(to_gray(gray), None, float(h), int(template), int(search))


# --------------------------------------------------------------------------- noise estimate
def estimate_noise_sigma(gray: np.ndarray, tile: int = 16, flat_frac: float = 0.1,
                         return_mask: bool = False):
    """Approximate noise standard deviation (8-bit units) from relatively flat paper regions.

    The image is split into ``tile`` x ``tile`` blocks. Paper blocks are the brighter half
    (this excludes the desk and dark shadow areas); of those, the ``flat_frac`` fraction with
    the lowest local variation are taken as flat paper without text. The estimate is the
    median standard deviation of those blocks.

    Approximate by design (proposal Sec. 5.3): illumination gradients and the phone's own
    image processing also affect local variation.
    """
    g = to_gray(gray).astype(np.float32)
    H, W = g.shape
    ny, nx = H // tile, W // tile
    b = g[:ny * tile, :nx * tile].reshape(ny, tile, nx, tile).swapaxes(1, 2).reshape(ny, nx, -1)
    means, stds = b.mean(-1), b.std(-1)
    paper = means >= np.median(means)
    cand = np.where(paper, stds, np.inf).ravel()
    n_keep = max(1, int(flat_frac * paper.sum()))
    idx = np.argsort(cand)[:n_keep]
    sigma = float(np.median(cand[idx]))
    if return_mask:
        mask = np.zeros(ny * nx, bool)
        mask[idx] = True
        return sigma, mask.reshape(ny, nx)
    return sigma


def estimate_noise_immerkaer(gray: np.ndarray) -> float:
    """Immerkaer (1996) fast noise estimate: the image is filtered with a Laplacian-difference
    mask that cancels smooth structure, and sigma = sqrt(pi/2) / (6 (W-2)(H-2)) * sum|response|.
    Strong edges (text) are excluded with a gradient threshold so they do not inflate the estimate."""
    g = to_gray(gray).astype(np.float32)
    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    r = np.abs(cv2.filter2D(g, -1, k))[1:-1, 1:-1]
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0)[1:-1, 1:-1]
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)[1:-1, 1:-1]
    mag = np.hypot(gx, gy)
    keep = mag < np.percentile(mag, 90)
    return float(np.sqrt(np.pi / 2) * r[keep].mean() / 6.0)


# --------------------------------------------------------------------------- proposed
def choose_h(sigma: float, k: float = 1.0, levels=H_LEVELS) -> float:
    """Pick the NLM strength from the small candidate set closest to k * sigma."""
    levels = np.asarray(levels, dtype=float)
    return float(levels[np.argmin(np.abs(levels - k * sigma))])


def adaptive_nlm(gray: np.ndarray, k: float = 1.0, levels=H_LEVELS, estimator: str = "flat"):
    """Noise-adaptive NLM. Returns (denoised, info) with the estimated sigma and chosen h.
    estimator: "flat" (flat paper blocks) or "immerkaer" (robust Laplacian estimate);
    chosen on the tuning pages."""
    g = to_gray(gray)
    sigma = estimate_noise_sigma(g) if estimator == "flat" else estimate_noise_immerkaer(g)
    h = choose_h(sigma, k, levels)
    return nlm_denoise(g, h), {"sigma_est": sigma, "h": h}


# --------------------------------------------------------------------------- simulation
def simulate_poisson_gaussian(clean: np.ndarray, peak: float, read_sigma: float,
                              rng: np.random.Generator | None = None) -> np.ndarray:
    """Add simulated low-light noise to a clean photo (uint8, gray or BGR).

    x = clean / 255;  y = (Poisson(peak * x) + N(0, read_sigma^2)) / peak
    peak       -- expected photon count for a white pixel (fewer photons = noisier)
    read_sigma -- read noise std, in photon units
    Noise std at intensity x is sqrt(peak * x + read_sigma^2) / peak (times 255).
    THIS IS A SIMULATION, not a real low-light photograph.
    """
    rng = rng or np.random.default_rng()
    x = clean.astype(np.float64) / 255.0
    y = (rng.poisson(peak * x) + rng.normal(0.0, read_sigma, x.shape)) / peak
    return np.clip(y * 255.0 + 0.5, 0, 255).astype(np.uint8)


METHODS = {
    "none": lambda g, p: (to_gray(g), {}),
    "gaussian": lambda g, p: (gaussian_denoise(g, p.get("ksize", 5)), {}),
    "nlm": lambda g, p: (nlm_denoise(g, p.get("h", 10)), {"h": p.get("h", 10)}),
    "adaptive_nlm": lambda g, p: adaptive_nlm(g, p.get("k", 1.0), estimator=p.get("estimator", "flat")),
}
