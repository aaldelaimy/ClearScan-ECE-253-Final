"""Dataset layout and metadata (proposal Sec. 4).

<root>/                (data/real, data/simulated)
  metadata.csv     one row per photograph (see COLUMNS)
  corners.json     {"<image file>": [[x,y] x4]}  manually selected page corners
  images/          the photographs, never modified (JPG/PNG/TIFF, or RAW .dng)
  clean/           aligned clean references (simulated noise only, for PSNR/SSIM)
  text/            optional per-dataset ground truth; otherwise data/pages/<page_id>.txt
  truth.json       known parameters for simulations (noise sigma, true corners)
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
PAGES_DIR = PROJECT / "data" / "pages"

COLUMNS = [
    "image",           # file name inside images/
    "page_id",         # unique printed-page ID, e.g. p04 -> data/pages/p04.txt
    "artifact",        # clean | shadow | noise | perspective | combined
    "split",           # tune | test  (by page; a page is never in both)
    "source",          # real | simulated_noise | simulated_warp | simulated_combined
    "distance_study",  # yes = part of the controlled 20/35/50 cm distance test (Sec. 4.1)
    "light",           # lighting condition
    "iso", "exposure_s",
    "angle_deg",       # camera angle
    "distance_cm",     # approximate lens-to-page distance
    "clean_ref",       # file in clean/ aligned with this image (simulated noise only)
    "notes",           # e.g. when phone processing made noise hard to control
]


def load(root) -> tuple[pd.DataFrame, dict]:
    root = Path(root)
    df = pd.read_csv(root / "metadata.csv", dtype=str).fillna("")
    cpath = root / "corners.json"
    corners = json.loads(cpath.read_text()) if cpath.exists() else {}
    return df, corners


def load_truth(root) -> dict:
    p = Path(root) / "truth.json"
    return json.loads(p.read_text()) if p.exists() else {}


def ground_truth(page_id: str, root=None) -> str:
    for d in ([Path(root) / "text"] if root else []) + [PAGES_DIR]:
        p = d / f"{page_id}.txt"
        if p.exists():
            return p.read_text()
    return ""


def page_info() -> dict:
    p = PAGES_DIR / "pages.json"
    return json.loads(p.read_text()) if p.exists() else {}


def read_image(root, name, sub="images") -> np.ndarray:
    path = Path(root) / sub / name
    if path.suffix.lower() == ".dng":  # RAW capture (Sec. 4): demosaic, no auto brightening
        import rawpy
        with rawpy.imread(str(path)) as raw:
            rgb = raw.postprocess(use_camera_wb=True, no_auto_bright=True, output_bps=8)
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(path)
    return img


def char_height_px(corners, page_id) -> float:
    """Approximate height of the printed body characters in image pixels (Sec. 5.7):
    page height in pixels (from the corners) x font size / 11 in page height."""
    info = page_info().get(page_id)
    if corners is None or not info:
        return float("nan")
    c = np.asarray(corners, dtype=float).reshape(4, 2)
    s = c.sum(1); d = np.diff(c, axis=1).ravel()
    tl, tr, br, bl = c[np.argmin(s)], c[np.argmin(d)], c[np.argmax(s)], c[np.argmax(d)]
    page_h = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2
    return float(page_h * (info["body_pt"] / 72.0) / 11.0)


def check_splits(df: pd.DataFrame):
    """The same printed page must never appear in both tune and test (Sec. 4)."""
    both = df.groupby("page_id")["split"].nunique()
    bad = both[both > 1].index.tolist()
    if bad:
        raise ValueError(f"pages appear in both tune and test: {bad}")
