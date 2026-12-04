"""Run the evaluation (proposal Sec. 5.8) on one or more dataset folders.

  python scripts/run_experiments.py                                   # real + simulated
  python scripts/run_experiments.py --data data/real --split test

Writes results/results.csv (one row per image x method) and saves the processed outputs
for the pages listed in --examples (for the input/output figures in the report).
Failed outputs are kept with CER = 1 and failed = True; nothing is silently dropped.
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh.dataset import check_splits, load, load_truth  # noqa: E402
from docenh.experiments import evaluate_image, load_params  # noqa: E402


def _task(args):
    root, row, corners, truth, save_dir = args
    return evaluate_image(root, row, load_params(), corners, truth, save_dir)


def fill_char_height(res: pd.DataFrame) -> pd.DataFrame:
    """Distance photos whose page corners are outside the frame (e.g. 20 cm: the page does not
    fit) have no corner-based character height. Estimate it from the same page and artifact at
    another distance: character height scales as 1 / distance."""
    if "char_height_px" not in res or "distance_study" not in res:
        return res
    res = res.copy()
    res["char_height_est"] = False
    ds = res[(res.distance_study.astype(str) == "yes") & pd.to_numeric(res.distance_cm, errors="coerce").notna()]
    for (page, art), g in ds.groupby(["page_id", "artifact"]):
        known = g.dropna(subset=["char_height_px"])
        if known.empty:
            continue
        k = known.iloc[0]
        ref = float(k.char_height_px) * float(k.distance_cm)
        miss = g.index[g.char_height_px.isna()]
        res.loc[miss, "char_height_px"] = ref / pd.to_numeric(res.loc[miss, "distance_cm"]).astype(float)
        res.loc[miss, "char_height_est"] = True
    return res


def main():
    default = [str(ROOT / "data" / d) for d in ("real", "simulated")
               if (ROOT / "data" / d / "metadata.csv").exists()]
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", default=default)
    ap.add_argument("--split", default="all", choices=["all", "tune", "test"])
    ap.add_argument("--examples", nargs="*", default=["p04"], help="page ids whose outputs are saved")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    a = ap.parse_args()
    if not a.data:
        sys.exit("no datasets found (data/real/metadata.csv missing?)")
    out = ROOT / "results"
    out.mkdir(exist_ok=True)

    tasks = []
    for d in a.data:
        df, corners = load(d)
        check_splits(df)
        truth = load_truth(d)
        if a.split != "all":
            df = df[df.split == a.split]
        missing = [n for n in df.image if n not in corners]
        if missing:
            print(f"WARNING [{Path(d).name}]: {len(missing)} photos have no clicked corners "
                  "(run scripts/select_corners.py); manual-corner methods will count as failed:",
                  ", ".join(missing[:8]))
        for _, r in df.iterrows():
            row = r.to_dict()
            save = out / "outputs" if row["page_id"] in a.examples else None
            tasks.append((d, row, corners, {row["image"]: truth.get(row["image"], {})}, save))

    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(_task, t) for t in tasks]
        for i, f in enumerate(as_completed(futs), 1):
            rows += f.result()
            if i % 10 == 0 or i == len(futs):
                print(f"{i}/{len(futs)} images", flush=True)

    res = pd.DataFrame(rows).sort_values(["source", "artifact", "image", "config"])
    res = fill_char_height(res)
    res.to_csv(out / "results.csv", index=False)
    print("wrote", out / "results.csv", len(res), "rows")
    test = res[res.split == "test"]
    if not test.empty:
        print(test.groupby(["source", "artifact", "config"])["cer"].agg(["mean", "median", "count"])
              .round(3).to_string())


if __name__ == "__main__":
    main()
