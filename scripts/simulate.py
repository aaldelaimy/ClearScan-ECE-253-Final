"""Supplemental simulations built from YOUR clean reference photos (proposal Sec. 4, 5.3, 5.8).

  python scripts/simulate.py            # reads data/real, writes data/simulated

(a) simulated_noise: Poisson-Gaussian noise added to each clean reference photo at several
    known levels. The clean photo is kept as the aligned reference -> PSNR / SSIM, and the
    known noise level is used to test the noise estimate before using it on real photos.
(b) simulated_warp: controlled synthetic perspective warps of each clean reference photo.
    The true page corners are known (your clicked corners mapped through the warp) ->
    geometric correction is evaluated by corner error, and OCR CER as usual.

(c) simulated_combined: each REAL shadow photo gets a synthetic perspective warp and then
    simulated low-light noise, so all three artifacts are present with known page corners.
    Two settings: easy (slight warp, low noise) and hard (strong warp, high noise).

Clean references: no separate clean set was photographed, so the flat, evenly lit photos
already in data/real stand in for them (see clean_sources): the 35 cm flat distance-study
photos, and the brightest noise level (level2, shot 1) for pages without one.

Every row is labeled source=simulated_*; these supplement, and never replace, the real
low-light / angled photographs. Needs corners clicked (scripts/select_corners.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh.dataset import COLUMNS, load, read_image  # noqa: E402
from docenh.noise import simulate_poisson_gaussian  # noqa: E402
from docenh.perspective import order_corners  # noqa: E402

# photons at white -> fewer = noisier; read noise in photon units
NOISE_LEVELS = {"low": (400, 3.0), "medium": (150, 3.0), "high": (60, 3.0)}
WARP_LEVELS = {"slight": 0.08, "medium": 0.16, "strong": 0.24}  # corner shift / image size
COMBINED_LEVELS = {"easy": ("slight", "low"), "hard": ("strong", "high")}  # (warp, noise)


def clean_sources(df):
    """One clean stand-in per page: a 35 cm flat distance photo if there is one, otherwise the
    brightest noise level (level2, shot 1). Explicit clean photos (artifact = clean, not distance
    study) are used first if they exist."""
    real = df[df.source == "real"]
    explicit = real[(real.artifact == "clean") & (real.distance_study != "yes")]
    flat35 = real[(real.artifact == "clean") & (real.distance_cm == "35")]
    bright = real[(real.artifact == "noise") & real.image.str.contains("_level2_1")]
    out = []
    for cand in (explicit, flat35, bright):
        for _, r in cand.iterrows():
            if r.page_id not in {o.page_id for o in out}:
                out.append(r)
    return pd.DataFrame(out)


def warp_with_corners(img, corners, strength, rng):
    Hm = random_warp(img.shape, strength, rng)
    warped = cv2.warpPerspective(img, Hm, (img.shape[1], img.shape[0]),
                                 flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    tc = cv2.perspectiveTransform(np.float32(corners).reshape(-1, 1, 2), Hm).reshape(4, 2)
    return warped, order_corners(tc).tolist()


def random_warp(shape, strength, rng):
    """Homography that moves the four image corners inward by random amounts
    (like viewing the page from an angle)."""
    h, w = shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    side = rng.integers(4)  # which edge appears farther away
    d = np.zeros((4, 2), np.float32)
    jit = lambda: rng.uniform(0.3, 1.0) * strength  # noqa: E731
    if side == 0:   d[0] = [jit() * w, 0]; d[1] = [-jit() * w, 0]
    elif side == 1: d[3] = [jit() * w, 0]; d[2] = [-jit() * w, 0]
    elif side == 2: d[0] = [0, jit() * h]; d[3] = [0, -jit() * h]
    else:           d[1] = [0, jit() * h]; d[2] = [0, -jit() * h]
    d += rng.uniform(-0.02, 0.02, (4, 2)).astype(np.float32) * [w, h]
    return cv2.getPerspectiveTransform(src, src + d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", default=str(ROOT / "data/real"))
    ap.add_argument("--out", default=str(ROOT / "data/simulated"))
    ap.add_argument("--seed", type=int, default=253)
    a = ap.parse_args()
    real, out = Path(a.real), Path(a.out)
    df, corners = load(real)
    clean = clean_sources(df)
    if clean.empty:
        sys.exit("No clean reference photos in data/real.")
    print("clean references:", ", ".join(clean.image))
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "clean").mkdir(exist_ok=True)
    rng = np.random.default_rng(a.seed)
    rows, truth, out_corners = [], {}, {}

    for _, r in clean.iterrows():
        img = read_image(real, r.image)
        stem = Path(r.image).stem
        base = {c: r.get(c, "") for c in COLUMNS} | {"distance_study": "no", "distance_cm": "",
                                                     "light": "", "iso": "", "exposure_s": ""}
        c_true = corners.get(r.image)

        # (a) simulated Poisson-Gaussian noise; clean photo kept as aligned reference
        clean_name = f"{stem}.png"
        cv2.imwrite(str(out / "clean" / clean_name), img)
        g_clean = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        for lvl, (peak, read) in NOISE_LEVELS.items():
            noisy = simulate_poisson_gaussian(img, peak, read, rng)
            name = f"{stem}_simnoise_{lvl}.png"
            cv2.imwrite(str(out / "images" / name), noisy)
            g = cv2.cvtColor(noisy, cv2.COLOR_BGR2GRAY).astype(np.float32)
            paper = g_clean >= np.percentile(g_clean, 75)
            truth[name] = {"sigma_true": float((g - g_clean)[paper].std()), "peak": peak, "read_sigma": read}
            if c_true:
                out_corners[name] = c_true
            rows.append({**base, "image": name, "artifact": "noise", "source": "simulated_noise",
                         "clean_ref": clean_name, "notes": f"simulated Poisson-Gaussian peak={peak} read={read}"})

        # (b) controlled synthetic perspective warp; true corners known
        if not c_true:
            print(f"skip warp for {r.image}: no corners clicked")
            continue
        for lvl, s in WARP_LEVELS.items():
            warped, tc = warp_with_corners(img, c_true, s, rng)
            name = f"{stem}_simwarp_{lvl}.png"
            cv2.imwrite(str(out / "images" / name), warped)
            truth[name] = {"corners": tc}
            out_corners[name] = tc  # stands in for manual selection
            rows.append({**base, "image": name, "artifact": "perspective", "source": "simulated_warp",
                         "clean_ref": "", "notes": f"synthetic perspective warp strength={s}"})

    # (c) real shadow photos + synthetic warp + simulated low-light noise
    shadows = df[(df.artifact == "shadow") & (df.source == "real")]
    for _, r in shadows.iterrows():
        c_true = corners.get(r.image)
        if not c_true:
            print(f"skip combined for {r.image}: no corners clicked")
            continue
        img = read_image(real, r.image)
        stem = Path(r.image).stem
        base = {c: r.get(c, "") for c in COLUMNS}
        for lvl, (wl, nl) in COMBINED_LEVELS.items():
            warped, tc = warp_with_corners(img, c_true, WARP_LEVELS[wl], rng)
            peak, read = NOISE_LEVELS[nl]
            noisy = simulate_poisson_gaussian(warped, peak, read, rng)
            name = f"{stem}_simcombined_{lvl}.png"
            cv2.imwrite(str(out / "images" / name), noisy)
            truth[name] = {"corners": tc, "peak": peak, "read_sigma": read}
            out_corners[name] = tc
            rows.append({**base, "image": name, "artifact": "combined", "source": "simulated_combined",
                         "clean_ref": "", "notes": f"real shadow photo + {wl} warp + {nl} simulated noise"})

    pd.DataFrame(rows, columns=COLUMNS).to_csv(out / "metadata.csv", index=False)
    (out / "corners.json").write_text(json.dumps(out_corners))
    (out / "truth.json").write_text(json.dumps(truth))
    print(len(rows), "simulated images ->", out)


if __name__ == "__main__":
    main()
