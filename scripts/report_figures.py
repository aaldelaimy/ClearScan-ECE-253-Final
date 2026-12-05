"""Figures for the final report (report/figures/), from results/results.csv and data/real.

  python scripts/report_figures.py

Test pages only. Proposed methods are drawn in blue, baselines in gray, so the figures also read
in black and white (the proposed bar is additionally hatched).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh import noise, perspective, shadow  # noqa: E402
from docenh.dataset import read_image  # noqa: E402
from docenh.experiments import combined_params, configs_for, load_params  # noqa: E402
from docenh.pipeline import run  # noqa: E402

OUT = ROOT / "report" / "figures"
BLUE, GRAY, LIGHT, INK, INK2 = "#2a78d6", "#9a9893", "#c9c7c0", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.edgecolor": LIGHT, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.6, "axes.axisbelow": True, "savefig.dpi": 300, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42})

LABEL = {"unprocessed": "unprocessed", "otsu": "Otsu", "adaptive": "adaptive Gaussian",
         "normalized_adaptive": "normalized + adaptive*", "gaussian": "Gaussian filter",
         "nlm": "NLM (fixed h)", "adaptive_nlm": "noise-adaptive NLM*", "affine": "affine (3 pts)",
         "homography": "homography (clicked)", "auto": "automatic corners*", "full": "full P→D→B*",
         "order_D_P_B": "order D→P→B", "omit_perspective": "no perspective",
         "omit_denoise": "no denoising", "omit_illum_binarize": "no illum. + binar."}
ORDER = {"shadow": ["unprocessed", "otsu", "adaptive", "normalized_adaptive"],
         "noise": ["unprocessed", "gaussian", "nlm", "adaptive_nlm"],
         "perspective": ["unprocessed", "affine", "homography", "auto"],
         "combined": ["unprocessed", "omit_perspective", "omit_denoise", "omit_illum_binarize",
                      "order_D_P_B", "full"]}
PROPOSED = {"normalized_adaptive", "adaptive_nlm", "auto", "full"}


def hbars(ax, sub, order, title):
    m = sub.groupby("config")["cer"].mean().reindex(order) * 100
    y = np.arange(len(order))
    for yi, (c, v) in enumerate(m.items()):
        prop = c in PROPOSED
        ax.barh(yi, v, height=0.64, color=BLUE if prop else GRAY, edgecolor="white", linewidth=0.8,
                hatch="////" if prop else None)
        ax.text(v, yi, f" {v:.1f}", va="center", color=INK, fontsize=7)
    ax.set_yticks(y, [LABEL[c] for c in order])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(10, np.nanmax(m.values)) * 1.28)
    ax.set_xlabel("mean CER (%)")
    ax.set_title(f"{title} ({sub.image.nunique()} images)", loc="left", color=INK)


def gray(img):
    return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    r = pd.read_csv(ROOT / "results/results.csv", dtype={"distance_study": str, "page_id": str})
    t = r[r.split == "test"]
    single = t[t.distance_study != "yes"]
    corners = json.loads((ROOT / "data/real/corners.json").read_text())
    real = ROOT / "data/real"

    # 1. example inputs, one per artifact + combined
    ex = [("p05_shadow_half_1.jpeg", "(a) shadow"), ("p08_noise_level4_1.jpeg", "(b) low light, level 4"),
          ("p09_perspective_steep_1.JPG", "(c) perspective, ~45°"), ("p06_combined_dist35cm_1.JPG", "(d) all three, 35 cm")]
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 2.35))
    for ax, (n, lab) in zip(axes, ex):
        im = cv2.cvtColor(read_image(real, n), cv2.COLOR_BGR2RGB)
        ax.imshow(im); ax.set_title(lab, color=INK); ax.axis("off")
    fig.tight_layout(w_pad=0.4); fig.savefig(OUT / "inputs.png"); plt.close(fig)

    # 2. single-artifact results on real photos
    fig, axes = plt.subplots(3, 1, figsize=(3.35, 4.3))
    for ax, a in zip(axes, ["shadow", "noise", "perspective"]):
        hbars(ax, single[(single.source == "real") & (single.artifact == a)], ORDER[a], f"{a}, real photos")
    fig.tight_layout(h_pad=0.8); fig.savefig(OUT / "single_real.pdf"); plt.close(fig)

    # 3. simulations: noise and warps
    fig, axes = plt.subplots(2, 1, figsize=(3.35, 2.9))
    hbars(axes[0], single[single.source == "simulated_noise"], ORDER["noise"], "noise, simulated Poisson–Gaussian")
    hbars(axes[1], single[single.source == "simulated_warp"], ORDER["perspective"], "perspective, synthetic warps")
    fig.tight_layout(h_pad=0.8); fig.savefig(OUT / "single_sim.pdf"); plt.close(fig)

    # 4. combined: stage omission and order, real and simulated
    fig, axes = plt.subplots(2, 1, figsize=(3.35, 3.4))
    rc = t[(t.source == "real") & (t.artifact == "combined") & ~t.config.str.endswith("_distance_windows")]
    hbars(axes[0], rc, ORDER["combined"], "all three artifacts, real photos")
    hbars(axes[1], single[single.source == "simulated_combined"], ORDER["combined"],
          "all three, real shadow + synthetic warp + sim. noise")
    fig.tight_layout(h_pad=0.8); fig.savefig(OUT / "combined.pdf"); plt.close(fig)

    # 5. distance study
    ds = t[t.distance_study == "yes"].assign(d=lambda x: pd.to_numeric(x.distance_cm))
    fig, axes = plt.subplots(1, 2, figsize=(3.4, 1.85), sharey=True)
    for ax, (art, cfgs, title) in zip(axes, [
            ("clean", [("unprocessed", GRAY, "o"), ("adaptive", INK2, "s"), ("normalized_adaptive", BLUE, "D")], "flat, even light"),
            ("combined", [("unprocessed", GRAY, "o"), ("full", BLUE, "D")], "all three artifacts")]):
        sub = ds[ds.artifact == art]
        for c, col, mk in cfgs:
            m = sub[sub.config == c].groupby("d")["cer"].mean() * 100
            ax.plot(m.index, m.values, color=col, lw=1.6, marker=mk, ms=5, markeredgecolor="white",
                    markeredgewidth=1, label=LABEL[c])
        ch = sub.groupby("d")["char_height_px"].mean()
        ax.set_xticks(ch.index, [f"{d:.0f} cm\n{h:.0f} px" for d, h in ch.items()])
        ax.set_title(title, loc="left", color=INK)
        ax.legend(frameon=False, fontsize=6, loc="upper center")
    axes[0].set_ylabel("mean CER (%)")
    fig.tight_layout(w_pad=0.5); fig.savefig(OUT / "distance.pdf"); plt.close(fig)

    # 6. noise estimate vs known simulated noise
    est = t[(t.source == "simulated_noise") & (t.config == "adaptive_nlm")].dropna(subset=["sigma_true", "sigma_est"])
    fig, ax = plt.subplots(figsize=(1.7, 1.7))
    ax.scatter(est.sigma_true, est.sigma_est, s=18, color=BLUE, edgecolor="white", linewidth=0.8, zorder=3)
    k, b = np.polyfit(est.sigma_true, est.sigma_est, 1)
    xs = np.linspace(0, est.sigma_true.max() * 1.05, 10)
    ax.plot(xs, k * xs + b, color=INK2, lw=1, ls="--")
    rho = np.corrcoef(est.sigma_true, est.sigma_est)[0, 1]
    ax.text(0.04, 0.93, f"r = {rho:.3f}", transform=ax.transAxes, va="top", fontsize=7, color=INK)
    ax.set_xlabel("true noise σ (8-bit)"); ax.set_ylabel("estimated σ̂")
    ax.set_xlim(0, None); ax.set_ylim(0, None)
    fig.savefig(OUT / "noise_estimate.pdf"); plt.close(fig)

    # 7. combined pipeline, stage by stage, on a real combined photo
    P = load_params(); Q = combined_params(P)
    n = "p06_combined_dist35cm_1.JPG"
    img = read_image(real, n)
    c = perspective.detect_corners(img)
    c = c if c is not None else np.float32(corners[n])
    rect = gray(perspective.homography_correct(img, c))
    den, _ = noise.METHODS["adaptive_nlm"](rect, Q["noise"]["adaptive_nlm"])
    binz = shadow.METHODS["normalized_adaptive"](den, Q["shadow"]["normalized_adaptive"])
    H, W = rect.shape
    crop = lambda a: a[int(0.08 * H):int(0.34 * H), int(0.06 * W):int(0.62 * W)]  # noqa: E731
    panels = [(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), "input"), (crop(rect), "1. perspective (auto)"),
              (crop(den), "2. noise-adaptive NLM"), (crop(binz), "3. normalize + threshold")]
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 1.75), gridspec_kw={"width_ratios": [0.55, 1, 1, 1]})
    for ax, (im, lab) in zip(axes, panels):
        ax.imshow(im, cmap="gray" if im.ndim == 2 else None, vmin=0, vmax=255)
        ax.set_title(lab, color=INK); ax.axis("off")
    fig.tight_layout(w_pad=0.3); fig.savefig(OUT / "stages.png"); plt.close(fig)

    # 8. shadow methods side by side on a page-region crop
    n = "p04_shadow_half_1.jpeg"
    page = gray(perspective.homography_correct(read_image(real, n), np.float32(corners[n])))
    sp = P["shadow"]
    outs = [(page, "unprocessed"), (shadow.METHODS["otsu"](page, {}), "Otsu"),
            (shadow.METHODS["adaptive"](page, sp["adaptive"]), "adaptive Gaussian"),
            (shadow.METHODS["normalized_adaptive"](page, sp["normalized_adaptive"]), "normalized + adaptive*")]
    H, W = page.shape
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 1.7))
    for ax, (im, lab) in zip(axes, outs):
        ax.imshow(im[int(0.45 * H):int(0.75 * H), int(0.05 * W):int(0.95 * W)], cmap="gray", vmin=0, vmax=255)
        ax.set_title(lab, color=INK); ax.axis("off")
    fig.tight_layout(w_pad=0.3); fig.savefig(OUT / "shadow_methods.png"); plt.close(fig)

    # 9. perspective: auto-detected outline + rectified page
    n = "p04_perspective_medium_1.JPG"
    img = read_image(real, n)
    c = perspective.detect_corners(img)
    vis = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).copy()
    cv2.polylines(vis, [np.int32(c).reshape(-1, 1, 2)], True, (42, 120, 214), 18)
    for p in c:
        cv2.circle(vis, tuple(int(v) for v in p), 45, (235, 104, 52), -1)
    fig, axes = plt.subplots(1, 2, figsize=(3.35, 2.25))
    axes[0].imshow(vis); axes[0].set_title("detected corners", color=INK)
    axes[1].imshow(gray(perspective.homography_correct(img, c)), cmap="gray", vmin=0, vmax=255)
    axes[1].set_title("homography output", color=INK)
    for ax in axes:
        ax.axis("off")
    fig.tight_layout(w_pad=0.3); fig.savefig(OUT / "perspective_example.png"); plt.close(fig)
    print("wrote", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
