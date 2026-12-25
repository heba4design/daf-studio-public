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


def metal_ring(y: np.ndarray, sr: int = config.SR) -> tuple[float, float]:
    """How much a stroke rings like metal (jingles / bells) instead of a plain skin: (hold, share) in dB.

    hold  = the top end (5-15 kHz) 100-160 ms after the hit, against its own attack: a skin dies
            away up there within a few dozen ms, metal rings keep shimmering.
    share = the top end's part of everything that sounds after the attack.
    """
    from scipy.signal import stft

    m = y.mean(axis=0) if y.ndim == 2 else y
    f, _, z = stft(m, fs=sr, nperseg=1024, noverlap=1024 - 128, boundary="zeros", padded=True)
    p = np.abs(z) ** 2
    fr = 128 / sr
    on = int(np.argmax(p.sum(axis=0)))
    hf = (f >= 5000) & (f <= 15000)
    e = p[hf].sum(axis=0)
    ref = float(e[on:on + 4].max()) + 1e-18
    late = e[on + int(0.1 / fr): on + int(0.16 / fr)]
    hold = 10 * np.log10(float(late.mean()) / ref + 1e-12) if late.size else -90.0
    a, b = on + int(0.025 / fr), on + int(0.2 / fr)
    share = 10 * np.log10(float(p[hf, a:b].sum()) / (float(p[:, a:b].sum()) + 1e-18) + 1e-12)
    return float(hold), float(share)


def has_jingles(taks: list[np.ndarray], sr: int = config.SR) -> bool:
    """True when a kit's tak strokes keep a metal shimmer (a daf with jingles, a riq, bells):
    such a kit is never used, only a plain daf and claps are."""
    if not taks:
        return False
    v = np.array([metal_ring(y, sr) for y in taks])
    hold, share = np.median(v, axis=0)
    return bool(hold > -24.5 and share > -22.0)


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


def load_claps(meta: dict | None) -> list[dict]:
    """A clap sound's real recordings (hand claps only, as recorded), loaded once."""
    if not meta or not meta.get("samples"):
        return []
    key = "claps:" + meta["id"]
    with _LOCK:
        if key not in _CACHE:
            _CACHE[key] = {"list": [_read(s) for s in meta["samples"]]}
        return _CACHE[key]["list"]


def clear_cache():
    with _LOCK:
        _CACHE.clear()
