"""Figures and tables for the final report from results/results.csv (proposal Sec. 5.8).

  python scripts/make_figures.py

TEST pages only. Real photos and simulations are always reported separately.
Outputs: results/figures/*.png and results/summary.md
"""
from __future__ import annotations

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

BLUE, GRAY, LIGHT, INK, INK2 = "#2a78d6", "#9a9893", "#c9c7c0", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": LIGHT, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#ecebe7", "grid.linewidth": 0.6, "axes.axisbelow": True, "figure.dpi": 150,
    "savefig.bbox": "tight"})

ORDER = {
    "clean": ["unprocessed"],
    "shadow": ["unprocessed", "otsu", "adaptive", "normalized_adaptive"],
    "noise": ["unprocessed", "gaussian", "nlm", "adaptive_nlm"],
    "perspective": ["unprocessed", "affine", "homography", "auto"],
    "combined": ["unprocessed", "omit_perspective", "omit_denoise", "omit_illum_binarize",
                 "order_D_P_B", "full"],
}
PROPOSED = {"shadow": "normalized_adaptive", "noise": "adaptive_nlm", "perspective": "auto", "combined": "full"}
LABEL = {"unprocessed": "unprocessed", "otsu": "Otsu", "adaptive": "adaptive Gaussian",
         "normalized_adaptive": "normalized + adaptive (proposed)", "gaussian": "Gaussian filter",
         "nlm": "NLM, fixed strength", "adaptive_nlm": "noise-adaptive NLM (proposed)",
         "affine": "affine (3 points)", "homography": "homography (4 manual corners)",
         "auto": "automatic corners (proposed)", "full": "full pipeline P→D→B",
         "order_D_P_B": "order D→P→B", "omit_perspective": "omit perspective",
         "omit_denoise": "omit denoising", "omit_illum_binarize": "omit illumination + binarization"}
SRC = {"real": "real photos", "simulated_noise": "simulated noise (Poisson–Gaussian)",
       "simulated_warp": "synthetic perspective warps",
       "simulated_combined": "real shadow photos + synthetic warp + simulated noise"}


def bars(ax, sub, art, title):
    order = [c for c in ORDER[art] if c in set(sub.config)]
    m = sub.groupby("config")["cer"].mean().reindex(order) * 100
    y = np.arange(len(order))
    ax.barh(y, m.values, height=0.62, color=[BLUE if c == PROPOSED.get(art) else GRAY for c in order],
            edgecolor="white", linewidth=1)
    for yi, v in zip(y, m.values):
        ax.text(v, yi, f" {v:.1f}", va="center", color=INK, fontsize=8)
    ax.set_yticks(y, [LABEL.get(c, c) for c in order])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(1.0, np.nanmax(m.values)) * 1.2)
    ax.set_xlabel("mean CER (%), lower is better")
    ax.set_title(f"{title} ({sub.image.nunique()} test images)", loc="left", color=INK, fontsize=10)


def table(s, cols=None):
    g = s.groupby("config")
    t = pd.DataFrame({"mean CER": g["cer"].mean(), "median CER": g["cer"].median(),
                      "images": g["image"].nunique(), "failed": g["failed"].sum().astype(int),
                      "time (s)": g["t_total"].mean()})
    return t.reindex(cols) if cols else t


def main():
    rdir = ROOT / "results"
    figs = rdir / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    r = pd.read_csv(rdir / "results.csv", dtype={"page_id": str, "distance_study": str})
    r["failed"] = r["failed"].fillna(False).astype(bool)
    t = r[r.split == "test"]
    main_set = t[t.distance_study != "yes"]
    md = ["# Results (test pages only)", "",
          "Failed outputs are included with CER = 1. Real photos and simulations are reported separately.", ""]

    # 1. per artifact and source: unprocessed vs the two methods vs the proposed modification
    for s in SRC:
        for a in ["shadow", "noise", "perspective", "combined"]:
            sub = main_set[(main_set.source == s) & (main_set.artifact == a)]
            if sub.empty:
                continue
            fig, ax = plt.subplots(figsize=(6.2, 0.55 * sub.config.nunique() + 1.0))
            bars(ax, sub, a, f"{a}, {SRC[s]}")
            fig.tight_layout(); fig.savefig(figs / f"cer_{a}_{s}.png"); plt.close(fig)
            md += [f"## {a} ({SRC[s]})", "",
                   table(sub, [c for c in ORDER[a] if c in set(sub.config)]).round(4).to_markdown(), ""]
    # real combined photos exist only in the distance study: report them pooled over distance
    rc = t[(t.source == "real") & (t.artifact == "combined")]
    if not rc.empty:
        fig, ax = plt.subplots(figsize=(6.2, 0.55 * rc.config.nunique() + 1.0))
        bars(ax, rc[~rc.config.str.endswith("_distance_windows")], "combined", "combined, real photos (20/35/50 cm pooled)")
        fig.tight_layout(); fig.savefig(figs / "cer_combined_real.png"); plt.close(fig)
        md += ["## combined (real photos, from the distance study, all distances pooled)", "",
               table(rc, [c for c in ORDER["combined"] if c in set(rc.config)]).round(4).to_markdown(), ""]
    c = main_set[(main_set.source == "real") & (main_set.artifact == "clean")]
    if not c.empty:
        md += [f"Clean reference photos: unprocessed mean CER {c.cer.mean():.4f}", ""]

    # 2. results by document and capture condition, not only the overall average
    for a in ["shadow", "noise", "perspective", "combined"]:
        sub = main_set[(main_set.artifact == a) & (main_set.source == "real")]
        if sub.empty:
            continue
        cols = [c for c in ORDER[a] if c in set(sub.config)]
        md += [f"### {a}: CER per document (real photos)", "",
               sub.pivot_table(index="page_id", columns="config", values="cer")[cols].round(3).to_markdown(), ""]
        txt = lambda c: sub[c].astype("string").fillna("")  # noqa: E731
        cond = txt("light") + " | angle " + txt("angle_deg") + " | ISO " + txt("iso")
        sub = sub.assign(condition=cond)
        md += [f"### {a}: CER per capture condition (real photos)", "",
               sub.pivot_table(index="condition", columns="config", values="cer")[cols].round(3).to_markdown(), ""]

    # 3. noise: PSNR/SSIM and the noise estimate on simulations with known noise
    if "psnr" in t:
        sn = t[(t.source == "simulated_noise") & t.psnr.notna()]
        if not sn.empty:
            q = sn.groupby("config")[["psnr", "ssim"]].mean().reindex(
                [c for c in ORDER["noise"] if c in set(sn.config)])
            md += ["## noise: PSNR / SSIM against the clean reference (simulated noise)", "",
                   q.round(3).to_markdown(), ""]
    est = r[(r.source == "simulated_noise") & (r.config == "adaptive_nlm")].dropna(subset=["sigma_true", "sigma_est"])
    if len(est) > 1:
        fig, ax = plt.subplots(figsize=(4.2, 3.6))
        ax.scatter(est.sigma_true, est.sigma_est, s=24, color=BLUE, edgecolor="white", linewidth=0.8)
        lim = max(est.sigma_true.max(), est.sigma_est.max()) * 1.1
        ax.plot([0, lim], [0, lim], color=LIGHT, lw=1, ls="--")
        rho = np.corrcoef(est.sigma_true, est.sigma_est)[0, 1]
        ax.set(xlim=(0, lim), ylim=(0, lim), xlabel="known noise σ (simulation)",
               ylabel="estimated σ (flat paper regions)")
        ax.set_title(f"noise estimate vs known noise (r = {rho:.3f})", loc="left", color=INK, fontsize=10)
        fig.tight_layout(); fig.savefig(figs / "noise_estimate.png"); plt.close(fig)
        md += [f"Noise estimate vs known simulated noise: r = {rho:.3f}.", ""]

    # 4. perspective: automatic vs manual fallback vs failed; corner error on known warps
    pa = t[t.perspective_used] if "perspective_used" in t else t[t.corner_mode.isin(["auto", "manual", "failed"])]
    pa = pa[pa.config.isin(["auto", "full", "order_D_P_B", "omit_denoise", "omit_illum_binarize"])]
    if not pa.empty:
        g = pa.groupby(["source", "config"])["corner_mode"].value_counts().unstack(fill_value=0)
        md += ["## automatic corner detection (manual = detection failed and manual corners were used)", "",
               g.to_markdown(), ""]
    ce = t[(t.source == "simulated_warp") & (t.config == "auto")]
    if "corner_err_px" in ce and ce.corner_err_px.notna().any():
        md += [f"Synthetic warps: median corner error {ce.corner_err_px.median():.1f} px; "
               f"{int((ce.corner_err_px > 15).sum())} of {len(ce)} above 15 px.", ""]

    # 5. distance study (Sec. 4.1, 5.7)
    ds = t[t.distance_study == "yes"]
    if not ds.empty:
        ds = ds.assign(distance_cm=pd.to_numeric(ds.distance_cm, errors="coerce"))
        kinds = [(k, sub) for k, sub in [("one artifact", ds[ds.artifact != "combined"]),
                                         ("all three artifacts", ds[ds.artifact == "combined"])] if not sub.empty]
        fig, axes = plt.subplots(1, len(kinds), figsize=(3.9 * len(kinds), 3.3), sharey=True, squeeze=False)
        for ax, (kind, sub) in zip(axes[0], kinds):
            series = [("unprocessed", GRAY)] + [(c, BLUE) for c in ("normalized_adaptive", "full") if c in set(sub.config)][:1]
            for cfg, col in series:
                m = sub[sub.config == cfg].groupby("distance_cm")["cer"].mean() * 100
                ax.plot(m.index, m.values, color=col, lw=2, marker="o", ms=6, markeredgecolor="white",
                        markeredgewidth=1.5, label=LABEL.get(cfg, cfg))
            ch = sub.groupby("distance_cm")["char_height_px"].mean()
            ax.set_xticks(ch.index, [f"{d:.0f} cm\n~{h:.0f} px chars" if h == h else f"{d:.0f} cm" for d, h in ch.items()])
            ax.set_title(kind, loc="left", color=INK, fontsize=10)
            ax.legend(frameon=False, fontsize=8)
        axes[0][0].set_ylabel("mean CER (%)")
        fig.suptitle("camera distance (native resolution, no upscaling)", x=0.02, ha="left", color=INK, fontsize=10)
        fig.tight_layout(); fig.savefig(figs / "cer_vs_distance.png"); plt.close(fig)
        dt = ds.pivot_table(index=["artifact", "config"], columns="distance_cm", values="cer", aggfunc="mean")
        chs = ds.groupby("distance_cm")["char_height_px"].mean().round(1)
        md += ["## distance study (native resolution, no upscaling)", "",
               "Approximate character height in pixels: " + ", ".join(f"{k:.0f} cm = {v}" for k, v in chs.items()), "",
               dt.round(4).to_markdown(), "",
               "`*_distance_windows`: same method with filter windows tuned for that distance on the tuning pages.", ""]

    # 6. processing time per stage
    tcols = [c for c in ["t_perspective", "t_denoise", "t_binarize", "t_ocr"] if c in t]
    tm = main_set[main_set.source == "real"].groupby(["artifact", "config"])[tcols].mean()
    if not tm.empty:
        md += ["## processing time per stage (seconds, mean, same computer)", "", tm.round(3).to_markdown(), ""]

    # 7. input / output figure
    out = rdir / "outputs"
    if out.exists():
        from docenh.dataset import read_image
        found = []
        for a in ["shadow", "noise", "perspective", "combined"]:
            prop = PROPOSED[a]
            rows = main_set[(main_set.artifact == a) & (main_set.config == prop) & (main_set.source == "real")]
            for _, rw in rows.iterrows():
                p = out / f"{Path(rw.image).stem}__{prop}.png"
                if p.exists():
                    found.append((prop, rw, p)); break
        if found:
            fig, axes = plt.subplots(len(found), 2, figsize=(6.4, 3.0 * len(found)), squeeze=False)
            for i, (prop, rw, p) in enumerate(found):
                inp = cv2.cvtColor(read_image(ROOT / "data/real", rw.image), cv2.COLOR_BGR2RGB)
                c0 = r[(r.image == rw.image) & (r.config == "unprocessed")].cer.mean()
                for j, (im, lab) in enumerate([(inp, f"{rw.image}\ninput, unprocessed (CER {c0 * 100:.1f}%)"),
                                               (cv2.imread(str(p), 0), f"{LABEL[prop]}\n(CER {rw.cer * 100:.1f}%)")]):
                    axes[i, j].imshow(im, cmap="gray" if im.ndim == 2 else None, vmin=0, vmax=255)
                    axes[i, j].set_title(lab, fontsize=7.5, loc="left", color=INK)
                    axes[i, j].axis("off")
            fig.tight_layout(); fig.savefig(figs / "examples.png", dpi=200); plt.close(fig)

    (rdir / "summary.md").write_text("\n".join(md))
    print("wrote", rdir / "summary.md", "and", sorted(p.name for p in figs.iterdir()))


if __name__ == "__main__":
    main()
