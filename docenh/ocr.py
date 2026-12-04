"""Single OCR engine with fixed settings for every method (proposal Sec. 5.8)."""
from __future__ import annotations

import os

import cv2
import numpy as np
import pytesseract

# One engine, one language, one config for all experiments.
TESS_LANG = "eng"
TESS_CONFIG = "--oem 1 --psm 6"  # one uniform block of text: the rectified page
os.environ.setdefault("OMP_THREAD_LIMIT", "1")  # we parallelize across images instead


def run_ocr(img: np.ndarray, target_width: int | None = None) -> str:
    """OCR an image. If ``target_width`` is set, the image is resized to that width
    (consistent scale). Leave it None for the distance study (no upscaling)."""
    if target_width and img.shape[1] != target_width:
        s = target_width / img.shape[1]
        interp = cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC
        img = cv2.resize(img, (target_width, int(round(img.shape[0] * s))), interpolation=interp)
    return pytesseract.image_to_string(img, lang=TESS_LANG, config=TESS_CONFIG)
