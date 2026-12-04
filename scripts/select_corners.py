"""Click the 4 page corners for each photo (manual baseline + fallback for auto detection).

  python scripts/select_corners.py --data data/real            # photos without corners yet
  python scripts/select_corners.py --data data/real --redo p04_shadow_1.jpg

A window opens per photo. Click the four page corners in any order (they are re-ordered
automatically). Keys: r = restart this photo, s = skip, q = save and quit.
The automatically detected corners (if any) are drawn in blue as a reference.
Saved to <data>/corners.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh.dataset import load, read_image  # noqa: E402
from docenh.perspective import detect_corners, order_corners  # noqa: E402


def pick(img, title):
    pts, state = [], {"action": None}
    fig, ax = plt.subplots(figsize=(8, 10))
    ax.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    auto = detect_corners(img)
    if auto is not None:
        ax.plot(*zip(*(list(auto) + [auto[0]])), color="#2a78d6", lw=1, label="auto")
    ax.set_title(f"{title}\nclick 4 corners | r=restart s=skip q=quit", fontsize=9)
    dots = []

    def on_click(e):
        if e.inaxes != ax or e.button != 1 or len(pts) >= 4:
            return
        pts.append([float(e.xdata), float(e.ydata)])
        dots.append(ax.plot(e.xdata, e.ydata, "o", color="#eb6834", ms=7)[0])
        fig.canvas.draw_idle()
        if len(pts) == 4:
            state["action"] = "done"
            plt.close(fig)

    def on_key(e):
        if e.key == "r":
            pts.clear()
            for d in dots:
                d.remove()
            dots.clear()
            fig.canvas.draw_idle()
        elif e.key in ("s", "q"):
            state["action"] = e.key
            plt.close(fig)

    fig.canvas.mpl_connect("button_press_event", on_click)
    fig.canvas.mpl_connect("key_press_event", on_key)
    plt.show()
    return (order_corners(pts).tolist() if len(pts) == 4 else None), state["action"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/real"))
    ap.add_argument("--redo", nargs="*", default=[])
    a = ap.parse_args()
    root = Path(a.data)
    df, corners = load(root)
    todo = [n for n in df.image if n not in corners or n in a.redo]
    print(len(todo), "photos to annotate")
    for n in todo:
        c, act = pick(read_image(root, n), n)
        if c is not None:
            corners[n] = c
            (root / "corners.json").write_text(json.dumps(corners, indent=1))
        if act == "q":
            break
    print("saved", root / "corners.json")


if __name__ == "__main__":
    main()
