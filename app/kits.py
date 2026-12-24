"""Daf / clap sample kits: real recorded strokes from the library only (nothing computer-made)."""
from __future__ import annotations

import threading

import numpy as np
import soundfile as sf

from . import config

_CACHE: dict[str, dict] = {}
_LOCK = threading.Lock()


def _brightness(y: np.ndarray) -> float:
    """Spectral centre of a stroke (Hz): how bright it sounds, to tell close strokes apart."""
    m = y.mean(axis=0)
    spec = np.abs(np.fft.rfft(m * np.hanning(len(m)), 8192))
    f = np.fft.rfftfreq(8192, 1 / config.SR)
    return float((spec * f).sum() / (spec.sum() + 1e-9))


def _read(s: dict) -> dict:
    y, _ = sf.read(str(config.LIBRARY_DIR / s["file"]), dtype="float32", always_2d=True)
    y = y.T
    if y.shape[0] == 1:
        y = np.repeat(y, 2, axis=0)
    return {"y": y, "gain": float(s.get("gain", 0.0)), "cen": _brightness(y)}


def close_strokes(lst: list[dict], n: int = 3, tol: float = 0.12) -> list[dict]:
    """The kit's main stroke and up to n-1 other recordings of it that sound the same (brightness
    within ``tol``): played in turn they sound like a player's hands, never like another daf."""
    if len(lst) < 2:
        return lst[:1]
    for s in lst:
        if "cen" not in s:
            s["cen"] = _brightness(s["y"])
    ref = lst[0]["cen"] or 1.0
    near = sorted((abs(s["cen"] - ref) / ref, k) for k, s in enumerate(lst[1:], 1))
    return [lst[0]] + [lst[k] for d, k in near if d <= tol][: n - 1]


def load_kit(kit_meta: dict | None, lend: dict | None = None) -> dict:
    """kit_meta: library entry with 'id' and 'samples' {cls: [{'file', 'gain'}]}, recorded daf.

    ``lend``: another real kit that lends the strokes this kit lacks (claps, usually).
    A stroke that no real kit has stays empty and is left out: it is never made up."""
    if not kit_meta or not kit_meta.get("samples"):
        raise ValueError("ما فيه طقم دف حقيقي في الموسوعة")
    key = kit_meta["id"]
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
        kit = {"id": key, "name": kit_meta.get("name", key)}
        for cls in ("dum", "tak", "clap"):
            kit[cls] = [_read(s) for s in kit_meta["samples"].get(cls, [])]
            if not kit[cls] and lend and lend.get("id") != key and lend.get("samples"):
                kit[cls] = [_read(s) for s in lend["samples"].get(cls, [])]
        if not kit["dum"] or not kit["tak"]:
            raise ValueError("طقم الدف ناقص: ما فيه دم أو تك")
        _CACHE[key] = kit
        return kit


def clear_cache():
    with _LOCK:
        _CACHE.clear()
