"""Evaluation metrics (proposal Sec. 5.8): CER (Eq. 3), PSNR, SSIM, processing time."""
from __future__ import annotations

import re
import time
from contextlib import contextmanager

import numpy as np
from rapidfuzz.distance import Levenshtein
from skimage.metrics import peak_signal_noise_ratio, structural_similarity


def normalize_text(s: str, lower: bool = False) -> str:
    s = s.replace("—", "-").replace("–", "-").replace("‘", "'").replace("’", "'")
    s = s.replace("“", '"').replace("”", '"').replace("ﬁ", "fi").replace("ﬂ", "fl")
    s = re.sub(r"\s+", " ", s).strip()
    return s.lower() if lower else s


def cer(hyp: str, ref: str, lower: bool = False) -> dict:
    """CER = (S + D + I) / N with N = len(reference). Whitespace is collapsed first.
    The raw value can exceed 1 when the OCR output contains many inserted characters (e.g. a
    binarized background read as text); "cer" is clipped at 1 (= nothing usable), the same value
    a failed output gets, and "cer_raw" keeps the unclipped value."""
    h, r = normalize_text(hyp, lower), normalize_text(ref, lower)
    ops = Levenshtein.editops(r, h)  # transform reference -> hypothesis
    S = sum(o.tag == "replace" for o in ops)
    D = sum(o.tag == "delete" for o in ops)
    I = sum(o.tag == "insert" for o in ops)
    N = max(1, len(r))
    raw = (S + D + I) / N
    return {"cer": min(1.0, raw), "cer_raw": raw, "S": S, "D": D, "I": I, "N": len(r)}


def psnr(ref: np.ndarray, test: np.ndarray) -> float:
    return float(peak_signal_noise_ratio(ref, test, data_range=255))


def ssim(ref: np.ndarray, test: np.ndarray) -> float:
    return float(structural_similarity(ref, test, data_range=255))


@contextmanager
def timer(store: dict, key: str):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        store[key] = store.get(key, 0.0) + time.perf_counter() - t0
