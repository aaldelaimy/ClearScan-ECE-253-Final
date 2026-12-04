"""Select parameters on the TUNING pages only (proposal Sec. 4, 5.2, 5.3, 5.5, 5.7).

  python scripts/tune.py                       # uses data/real
  python scripts/tune.py --data data/real data/simulated   # as used for the final results

  shadow (5.2): vary the background-estimation kernel size and the adaptive threshold window
                (normalized + adaptive); the adaptive-Gaussian baseline gets the same window grid.
  noise  (5.3): try several settings -- Gaussian kernel, fixed NLM strength, and k in h ~ k*sigma
                for the noise-adaptive NLM (which then picks from a small number of strengths).
  distance (5.7): for distance-study photos, the best filter windows at each distance.
  combined (5.5): the full pipeline's shadow and noise settings, tuned on the combined tuning
                images (real combined photos + simulated combined images of the tuning pages).
Settings are then kept fixed for the test pages and for the combined pipeline (5.5).
Writes config/params.json and results/tuning.csv.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh import noise  # noqa: E402
from docenh.dataset import ground_truth, load, load_truth, read_image  # noqa: E402
from docenh.experiments import (DEFAULT_PARAMS, OCR_WIDTH, PARAMS_PATH, config_artifact,  # noqa: E402
                                configs_for, load_params)
from docenh.metrics import cer  # noqa: E402
from docenh.ocr import run_ocr  # noqa: E402
from docenh.pipeline import run  # noqa: E402

KSIZES = [51, 101, 151, 251]       # background-estimation kernel (pixels)
BLOCKS = [7, 11, 15, 25, 41, 61]   # adaptive threshold window (pixels)
CS = [5, 10, 15]                   # adaptive threshold constant
GRIDS = {
    ("shadow", "adaptive"): {"block": BLOCKS, "C": CS},
    ("shadow", "normalized_adaptive"): {"ksize": KSIZES, "block": BLOCKS, "C": CS, "bg_method": ["morph", "gaussian"],
                                        "thresh": ["adaptive", "otsu"]},
    ("noise", "gaussian"): {"ksize": [3, 5, 7]},
    ("noise", "nlm"): {"h": list(noise.H_LEVELS)},
    ("noise", "adaptive_nlm"): {"k": [0.5, 0.75, 1.0, 1.5, 2.0, 3.0], "estimator": ["flat", "immerkaer"]},
}


def _eval(args):
    cv2.setNumThreads(1)
    root, row, corner, grp, method, params, native = args
    P = load_params()
    cfg = next(c for c in configs_for(config_artifact(row), P) if c.name == method)
    cfg.params[grp] = {**cfg.params[grp], **params}
    out, _ = run(read_image(root, row["image"]), cfg, corner)
    text = run_ocr(out, None if native else OCR_WIDTH)
    return {"image": row["image"], "artifact": row["artifact"], "distance_cm": row.get("distance_cm", ""),
            "distance_study": native, "group": grp, "method": method, "params": json.dumps(params),
            "cer": cer(text, ground_truth(row["page_id"], root))["cer"]}


COMBINED_GRID = {"ksize": [151, 251], "block": [15, 25, 41, 61], "C": [10, 15],
                 "thresh": ["adaptive", "otsu"], "k": [1.0, 1.5, 2.0, 3.0]}


def _eval_combined(args):
    """One combined tuning run: the full pipeline P->D->B with one shadow + noise setting."""
    cv2.setNumThreads(1)
    root, row, corner, shadow_p, noise_p, native, truth = args
    P = load_params()
    cfg = next(c for c in configs_for("combined", P) if c.name == "full")
    cfg.params["shadow"] = {**cfg.params["shadow"], **shadow_p}
    cfg.params["noise"] = {**cfg.params["noise"], **noise_p}
    out, _ = run(read_image(root, row["image"]), cfg, corner)
    text = run_ocr(out, None if native else OCR_WIDTH)
    return {"image": row["image"], "artifact": "combined", "distance_cm": row.get("distance_cm", ""),
            "distance_study": native, "group": "combined", "method": "full",
            "params": json.dumps({"shadow": shadow_p, "noise": noise_p}),
            "cer": cer(text, ground_truth(row["page_id"], root))["cer"]}


def run_tasks(tasks, workers, fn=None):
    with ProcessPoolExecutor(workers) as ex:
        return pd.DataFrame(list(ex.map(fn or _eval, tasks, chunksize=2)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", default=[str(ROOT / "data/real")])
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    a = ap.parse_args()
    rows = []
    for d in a.data:
        df, corners = load(d)
        truth = load_truth(d)
        for _, r in df[df.split == "tune"].iterrows():
            rows.append((d, r.to_dict(), corners.get(r.image) or truth.get(r.image, {}).get("corners")))
    if not rows:
        sys.exit("no tuning photos found (split = tune)")

    # stage 1: single-artifact photos (not the distance study), consistent OCR scale
    tasks = []
    for (grp, method), grid in GRIDS.items():
        for vals in itertools.product(*grid.values()):
            params = dict(zip(grid.keys(), vals))
            for d, r, c in rows:
                if r["artifact"] == grp and r.get("distance_study", "") != "yes" and r.get("source") == "real":
                    tasks.append((d, r, c, grp, method, params, False))
    print(len(tasks), "single-artifact tuning runs")
    res = run_tasks(tasks, a.workers) if tasks else pd.DataFrame()

    best = load_params()  # keep anything not re-tuned
    if not res.empty:
        summary = res.groupby(["group", "method", "params"])["cer"].mean().reset_index()
        for (grp, method), sub in summary.groupby(["group", "method"]):
            top = sub.sort_values("cer").iloc[0]
            best[grp][method].update(json.loads(top["params"]))
            print(f"  {grp:6s} {method:20s} best {top['params']:55s} mean CER {top['cer']:.4f}")
    PARAMS_PATH.parent.mkdir(exist_ok=True)
    PARAMS_PATH.write_text(json.dumps(best, indent=2))

    # stage 2: distance study -- best windows at each distance (native resolution)
    tasks = []
    for d, r, c in rows:
        if r.get("distance_study", "") != "yes" or not r.get("distance_cm"):
            continue
        uses_norm = [cfg.name for cfg in configs_for(config_artifact(r), best) if cfg.binarize == "normalized_adaptive"]
        for name in uses_norm[:1]:  # the proposed configuration for this artifact
            for ks, bl in itertools.product(KSIZES, BLOCKS):
                tasks.append((d, r, c, "shadow", name, {"ksize": ks, "block": bl}, True))
    if tasks:
        print(len(tasks), "distance-window tuning runs")
        dres = run_tasks(tasks, a.workers)
        res = pd.concat([res, dres], ignore_index=True)
        dsum = dres.groupby(["distance_cm", "params"])["cer"].mean().reset_index()
        best["distance_windows"] = {}
        for cm, sub in dsum.groupby("distance_cm"):
            top = sub.sort_values("cer").iloc[0]
            best["distance_windows"][str(cm)] = json.loads(top["params"])
            print(f"  distance {cm} cm: best windows {top['params']}  mean CER {top['cer']:.4f}")
        PARAMS_PATH.write_text(json.dumps(best, indent=2))

    # stage 3: combined pipeline -- tuned on the combined tuning images (real + simulated combined)
    tasks = []
    for d, r, c in rows:
        if r["artifact"] != "combined":
            continue
        native = r.get("distance_study", "") == "yes"
        for vals in itertools.product(*COMBINED_GRID.values()):
            g = dict(zip(COMBINED_GRID.keys(), vals))
            if g["thresh"] == "otsu" and (g["block"], g["C"]) != (COMBINED_GRID["block"][0], COMBINED_GRID["C"][0]):
                continue  # block and C are unused with Otsu
            sp = {k: g[k] for k in ("ksize", "block", "C", "thresh")}
            tasks.append((d, r, c, sp, {"k": g["k"]}, native, None))
    if tasks:
        print(len(tasks), "combined-pipeline tuning runs")
        cres = run_tasks(tasks, a.workers, _eval_combined)
        res = pd.concat([res, cres], ignore_index=True)
        top = cres.groupby("params")["cer"].mean().sort_values()
        best["combined"] = json.loads(top.index[0])
        print(f"  combined best {top.index[0]}  mean CER {top.iloc[0]:.4f}")
        PARAMS_PATH.write_text(json.dumps(best, indent=2))

    (ROOT / "results").mkdir(exist_ok=True)
    res.to_csv(ROOT / "results" / "tuning.csv", index=False)
    print("wrote", PARAMS_PATH, "and", ROOT / "results/tuning.csv")


if __name__ == "__main__":
    main()
