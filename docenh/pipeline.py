"""Combined pipeline (proposal Fig. 1, Sec. 5.1, 5.5, 5.6).

Default order: perspective -> denoise -> illumination correction + binarization -> OCR.
Any stage can be set to "none" (stage-omission tests) and the order of the first two
stages can be swapped (e.g. denoise before perspective).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import noise, perspective, shadow
from .metrics import timer
from .shadow import to_gray


@dataclass
class PipelineConfig:
    name: str = "full"
    order: tuple = ("perspective", "denoise", "binarize")
    perspective: str = "auto"      # none | page | affine | homography (manual) | auto (proposed, manual fallback)
    denoise: str = "adaptive_nlm"  # none | gaussian | nlm | adaptive_nlm
    binarize: str = "normalized_adaptive"  # none | otsu | adaptive | normalized_adaptive
    aspect: float | None = None    # page h/w; None -> keep photographed proportions
    params: dict = field(default_factory=dict)  # {"shadow": {...}, "noise": {...}}


def _stage_perspective(img, cfg, manual_corners, info):
    m = cfg.perspective
    info["corner_mode"] = "n/a"
    if m == "none":
        return img
    if m == "page":  # page region via clicked corners when they exist, otherwise the full frame
        if manual_corners is None:
            return img
        info["corner_mode"] = "manual"
        return perspective.homography_correct(img, manual_corners, cfg.aspect)
    if m == "auto":
        out, c, mode = perspective.auto_correct(img, manual_corners, cfg.aspect)
        info["corner_mode"], info["corners"] = mode, None if c is None else c.tolist()
        return out
    if manual_corners is None:
        info["corner_mode"] = "failed"
        return img
    info["corner_mode"] = "manual"
    info["corners"] = perspective.order_corners(manual_corners).tolist()
    if m == "homography":
        return perspective.homography_correct(img, manual_corners, cfg.aspect)
    if m == "affine":
        return perspective.affine_correct(img, manual_corners, cfg.aspect)
    raise ValueError(m)


def _stage_denoise(img, cfg, info):
    out, extra = noise.METHODS[cfg.denoise](to_gray(img), cfg.params.get("noise", {}))
    info.update(extra)
    return out


def _stage_binarize(img, cfg, info):
    g = to_gray(img)
    if cfg.binarize == "none":
        return g
    return shadow.METHODS[cfg.binarize](g, cfg.params.get("shadow", {}))


def run(img: np.ndarray, cfg: PipelineConfig, manual_corners=None):
    """Run the pipeline. Returns (output_image, info) where info holds per-stage times
    (seconds), the corner-detection mode, and the noise estimate / chosen NLM h."""
    info: dict = {"times": {}}
    cur = img
    for stage in cfg.order:
        with timer(info["times"], stage):
            if stage == "perspective":
                cur = _stage_perspective(cur, cfg, manual_corners, info)
            elif stage == "denoise":
                cur = _stage_denoise(cur, cfg, info)
            elif stage == "binarize":
                cur = _stage_binarize(cur, cfg, info)
            else:
                raise ValueError(stage)
    info["time_total"] = sum(info["times"].values())
    return to_gray(cur), info
