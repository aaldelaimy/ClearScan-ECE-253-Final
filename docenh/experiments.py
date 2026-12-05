"""Experiment definitions (proposal Sec. 5.2-5.8), shared by tune.py and run_experiments.py.

For every image the "unprocessed" photograph (grayscale only) is evaluated alongside:
  shadow       Otsu | adaptive Gaussian | normalized + adaptive (Eq. 1)          (Sec. 5.2)
  noise        Gaussian (fixed kernel) | NLM (fixed h) | noise-adaptive NLM       (Sec. 5.3)
  perspective  affine (3 pts) | homography (4 manual corners) | automatic corners (Sec. 5.4)
  combined     full pipeline P->D->B (Fig. 1) | alternative order D->P->B |
               each stage left out in turn                                        (Sec. 5.5, 5.6)
Distance-study photos (Sec. 4.1, 5.7) use the same settings and are OCR'd at native resolution
(no upscaling); configurations with the proposed illumination step are additionally run with
filter windows tuned for that distance on the tuning pages.
"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

import cv2
import numpy as np

from . import perspective
from .dataset import PROJECT, char_height_px, ground_truth, read_image
from .metrics import cer, psnr, ssim
from .ocr import run_ocr
from .pipeline import PipelineConfig, run

OCR_WIDTH = 2000  # "resized to a consistent scale where practical" (Sec. 5.8)
PARAMS_PATH = PROJECT / "config" / "params.json"

# Untuned starting values; scripts/tune.py overwrites them using the tuning pages only.
DEFAULT_PARAMS = {
    "shadow": {
        "adaptive": {"block": 31, "C": 10},
        "normalized_adaptive": {"ksize": 101, "block": 31, "C": 10, "m": 230, "bg_method": "morph"},
    },
    "noise": {
        "gaussian": {"ksize": 5},
        "nlm": {"h": 10},
        "adaptive_nlm": {"k": 1.0},
    },
    "distance_windows": {},  # {"20": {"ksize": .., "block": ..}, ...}
    # settings for the combined pipeline, tuned on the combined tuning images (overrides above)
    "combined": {"shadow": {}, "noise": {}},
}

FULL = dict(perspective="auto", denoise="adaptive_nlm", binarize="normalized_adaptive")


def load_params(path=PARAMS_PATH) -> dict:
    out = json.loads(json.dumps(DEFAULT_PARAMS))
    p = Path(path)
    if p.exists():
        loaded = json.loads(p.read_text())
        for grp in ("shadow", "noise"):
            for m in out[grp]:
                out[grp][m].update(loaded.get(grp, {}).get(m, {}))
        out["distance_windows"] = loaded.get("distance_windows", {})
        for grp in ("shadow", "noise"):
            out["combined"][grp].update(loaded.get("combined", {}).get(grp, {}))
    return out


def make_cfg(name, P, perspective="none", denoise="none", binarize="none",
             order=("perspective", "denoise", "binarize")) -> PipelineConfig:
    return PipelineConfig(
        name=name, order=order, perspective=perspective, denoise=denoise, binarize=binarize,
        params={"shadow": dict(P["shadow"].get(binarize, {})), "noise": dict(P["noise"].get(denoise, {}))})


def configs_for(artifact: str, P: dict) -> list[PipelineConfig]:
    # Single-artifact shadow / noise photos: every method, including "unprocessed", is evaluated
    # on the page region only (rectified with the clicked corners), so OCR sees the same page
    # area for every method and the background is excluded.
    page = {"shadow": "homography", "noise": "homography", "distance_flat": "page"}.get(artifact, "none")
    cfgs = [make_cfg("unprocessed", P, perspective=page)]
    if artifact in ("shadow", "distance_flat"):
        cfgs += [make_cfg(b, P, perspective=page, binarize=b) for b in ("otsu", "adaptive", "normalized_adaptive")]
    elif artifact == "noise":
        cfgs += [make_cfg(d, P, perspective=page, denoise=d) for d in ("gaussian", "nlm", "adaptive_nlm")]
    elif artifact == "perspective":
        cfgs += [make_cfg(p, P, perspective=p) for p in ("affine", "homography", "auto")]
    elif artifact == "combined":
        P = combined_params(P)
        cfgs += [
            make_cfg("full", P, **FULL),
            make_cfg("order_D_P_B", P, **FULL, order=("denoise", "perspective", "binarize")),
            make_cfg("omit_perspective", P, **{**FULL, "perspective": "none"}),
            make_cfg("omit_denoise", P, **{**FULL, "denoise": "none"}),
            make_cfg("omit_illum_binarize", P, **{**FULL, "binarize": "none"}),
        ]
    elif artifact != "clean":
        raise ValueError(f"unknown artifact {artifact!r}")
    return cfgs


def combined_params(P: dict) -> dict:
    """Parameters for the combined pipeline: the single-artifact settings, overridden by the
    settings tuned on the combined tuning images (same values for every combined variant)."""
    Q = json.loads(json.dumps(P))
    Q["shadow"]["normalized_adaptive"].update(P.get("combined", {}).get("shadow", {}))
    Q["noise"]["adaptive_nlm"].update(P.get("combined", {}).get("noise", {}))
    return Q


def config_artifact(row: dict) -> str:
    """Which method set to run. Flat, evenly lit distance-study photos (artifact = clean) are
    run through the binarization methods on the page region (at 20 cm the page fills the frame,
    so the full frame is used)."""
    if row.get("artifact") == "clean" and str(row.get("distance_study", "")).lower() == "yes":
        return "distance_flat"
    return row["artifact"]


def distance_window_cfgs(cfgs, P, distance_cm):
    """Copies of configs that use the proposed illumination step, with windows tuned for the
    nearest tuned distance (Sec. 5.7: are larger windows needed closer to the phone?)."""
    dw = P.get("distance_windows") or {}
    if not dw or distance_cm in ("", None):
        return []
    key = min(dw, key=lambda k: abs(float(k) - float(distance_cm)))
    out = []
    for c in cfgs:
        if c.binarize == "normalized_adaptive":
            c2 = PipelineConfig(**{**c.__dict__, "name": c.name + "_distance_windows",
                                   "params": {**c.params, "shadow": {**c.params["shadow"], **dw[key]}}})
            out.append(c2)
    return out


def evaluate_image(root, row: dict, P: dict, corners: dict, truth: dict,
                   save_dir: Path | None = None) -> list[dict]:
    """Run every configuration for this image's artifact; one result row per configuration."""
    cv2.setNumThreads(1)
    root = Path(root)
    img = read_image(root, row["image"])
    manual = corners.get(row["image"])
    gt = ground_truth(row["page_id"], root)
    t = truth.get(row["image"], {})
    dist_study = str(row.get("distance_study", "")).lower() == "yes"
    cfgs = configs_for(config_artifact(row), P)
    if dist_study:
        cfgs += distance_window_cfgs(cfgs, P, row.get("distance_cm"))
    clean = None
    if row.get("clean_ref"):
        clean = cv2.cvtColor(read_image(root, row["clean_ref"], sub="clean"), cv2.COLOR_BGR2GRAY)
    ch = char_height_px(manual if manual is not None else t.get("corners"), row["page_id"])

    rows = []
    for cfg in cfgs:
        rec = {k: row.get(k, "") for k in ("image", "page_id", "artifact", "split", "source",
                                           "distance_study", "distance_cm", "light", "iso",
                                           "exposure_s", "angle_deg", "notes")}
        rec.update(config=cfg.name, char_height_px=ch, sigma_true=t.get("sigma_true", np.nan))
        try:
            out, info = run(img, cfg, manual)
            rec["corner_mode"] = info.get("corner_mode", "n/a")
            rec["failed"] = rec["corner_mode"] == "failed"
            t0 = time.perf_counter()
            text = run_ocr(out, None if dist_study else OCR_WIDTH)
            rec["t_ocr"] = time.perf_counter() - t0
            rec.update(cer(text, gt))
            if rec["failed"]:  # no corrected output was produced -> counted, not excluded
                rec["cer"] = 1.0
            rec["sigma_est"] = info.get("sigma_est", np.nan)
            rec["nlm_h"] = info.get("h", np.nan)
            for k, v in info["times"].items():
                rec[f"t_{k}"] = v
            rec["t_total"] = info["time_total"]
            if "corners" in t and info.get("corners") is not None and cfg.perspective == "auto":
                rec["corner_err_px"] = perspective.corner_error(info["corners"], t["corners"])
            if clean is not None and cfg.binarize == "none":
                ref = clean
                if cfg.perspective in ("homography", "page") and manual is not None:
                    # simulated noise is pixel-aligned with its clean photo: rectify the clean
                    # reference with the same corners so PSNR / SSIM compare the same page region
                    ref = perspective.homography_correct(clean, manual, cfg.aspect)
                if out.shape == ref.shape:
                    rec["psnr"], rec["ssim"] = psnr(ref, out), ssim(ref, out)
            if save_dir is not None:
                save_dir.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(save_dir / f"{Path(row['image']).stem}__{cfg.name}.png"), out)
        except Exception as e:
            rec.update({"cer": 1.0, "failed": True, "error": f"{type(e).__name__}: {e}",
                        "traceback": traceback.format_exc(limit=2)})
        rows.append(rec)
    return rows
