"""Create/refresh data/real/metadata.csv from the photos in data/real/images/.

  python scripts/init_real_dataset.py

File naming (lets the script fill columns automatically):
    <page>_<artifact>_<description>.<ext>
      p04_clean_1.jpg                    clean reference (directly above, even light)
      p05_shadow_lamp-left_2.jpg         artifact = clean | shadow | noise | perspective | combined
      p02_noise_level3_1.dng             RAW is fine (.dng)
      p06_shadow_dist35cm_1.jpg          "dist<NN>cm" = part of the controlled distance study
      p06_combined_dist50cm_1.jpg
ISO and exposure time are read from EXIF when present. Rows you already edited are kept;
only new photos are appended. The split (tune/test) comes from the page ID.
Fill in light / angle_deg / distance_cm / notes by hand afterwards.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
from PIL import ExifTags, Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh.dataset import COLUMNS  # noqa: E402

REAL = ROOT / "data/real"
ARTS = ["clean", "shadow", "noise", "perspective", "combined"]
EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".dng")


def exif(path):
    try:
        ex = Image.open(path).getexif()
        tags = {ExifTags.TAGS.get(k, k): v for k, v in {**ex, **ex.get_ifd(0x8769)}.items()}
        iso = tags.get("ISOSpeedRatings") or tags.get("PhotographicSensitivity") or ""
        exp = tags.get("ExposureTime")
        return str(iso), (f"{float(exp):.5f}" if exp else "")
    except Exception:
        return "", ""


def main():
    (REAL / "images").mkdir(parents=True, exist_ok=True)
    splits = json.loads((ROOT / "data/pages/splits.json").read_text())
    meta = REAL / "metadata.csv"
    df = pd.read_csv(meta, dtype=str).fillna("") if meta.exists() else pd.DataFrame(columns=COLUMNS)
    known = set(df.image)
    new = []
    for p in sorted((REAL / "images").iterdir()):
        if p.suffix.lower() not in EXTS or p.name in known:
            continue
        stem = p.stem.lower()
        m = re.match(r"(p\d\d)_", stem)
        pid = m.group(1) if m else ""
        art = next((x for x in ARTS if f"_{x}" in stem), "")
        dm = re.search(r"dist(\d+)cm", stem)
        iso, exp = exif(p)
        # capture condition from the file name: noise light level, shadow type, camera angle
        lv = re.search(r"_(level\d)", stem)
        sh = re.search(r"_shadow_([a-z-]+?)_\d", stem)
        ang = re.search(r"_perspective_(slight|medium|steep)", stem)
        light = lv.group(1) if lv else (f"shadow {sh.group(1)}" if sh else "")
        angle = {"slight": "15", "medium": "30", "steep": "45"}[ang.group(1)] if ang else ""
        new.append({"image": p.name, "page_id": pid, "artifact": art, "split": splits.get(pid, ""),
                    "source": "real", "distance_study": "yes" if dm else "no", "light": light,
                    "iso": iso, "exposure_s": exp, "angle_deg": angle,
                    "distance_cm": dm.group(1) if dm else "", "clean_ref": "", "notes": ""})
    df = pd.concat([df, pd.DataFrame(new, columns=COLUMNS)], ignore_index=True)
    df.to_csv(meta, index=False)
    print(f"{len(new)} new photos added; {len(df)} total -> {meta}")
    bad = df[(df.page_id == "") | (df.artifact == "")]
    if len(bad):
        print("Fix the name or fill page_id / artifact for:", ", ".join(bad.image))
    print(df.groupby(["artifact", "split"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
