"""Words the user takes out of the song (a word that is not allowed, for instance).

A removed word leaves the song with its time: the parts before and after it meet in a short
crossfade, in every voice at once (the daf is arranged again on the new time line; its sound is
never touched). Times are the song's own seconds, like the user's marks.

Where the join lands on the beat matters for the daf:
  * "beat": the part taken out is a whole number of beats (widened or narrowed a little inside the
    quiet around the word), so the beat goes on without a stumble: the daf plays on, its bar just
    a few beats shorter.
  * "exact": the word alone is taken out (widening it would eat a neighbouring word). The daf plays
    on through the join: each stroke stays on its own moment of the song, the strokes inside the
    removed part are left out, and none is played right on the join (no double stroke).

A voice the user silences (the lead singer alone, or his group alone) keeps the song's time: that
voice fades out and back in over the part, the other voice and the daf go on as they are.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

HOP = 0.005          # seconds per envelope frame
SOFT = {"short": 0.5, "auto": 1.0, "long": 2.5}
MODES = ("beat", "exact")
MAX_WORDS = 200
VOICES = ("lead", "back")  # the lead singer, his group (the rest of the voice)


def clean(words, duration: float) -> list[dict]:
    """The user's removed words, checked and tidied: inside the song, at least 50 ms long, sorted;
    where two overlap, the later one wins."""
    out: list[dict] = []
    for w in (words if isinstance(words, list) else [])[:MAX_WORDS]:
        try:
            a, b = float(w["t0"]), float(w["t1"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(a) and math.isfinite(b)):
            continue
        a, b = max(0.0, min(a, b)), min(float(duration), max(a, b))
        if b - a < 0.05:
            continue
        mode = w.get("mode") if w.get("mode") in MODES else "exact"
        soft = w.get("soft") if w.get("soft") in SOFT else "auto"
        try:
            fade = float(w.get("fade") or 0.03)
        except (TypeError, ValueError):
            fade = 0.03
        fade = min(0.3, max(0.005, fade if math.isfinite(fade) else 0.03))
        item = {"t0": round(a, 4), "t1": round(b, 4), "mode": mode, "soft": soft, "fade": round(fade, 4)}
        raw = w.get("raw")
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            try:
                item["raw"] = [round(float(raw[0]), 3), round(float(raw[1]), 3)]
            except (TypeError, ValueError):
                pass
        out = [o for o in out if o["t1"] <= a or o["t0"] >= b] + [item]
    out.sort(key=lambda w: w["t0"])
    return out


def total(words: list[dict]) -> float:
    return float(sum(w["t1"] - w["t0"] for w in words))


def pieces(a: float, b: float, words: list[dict]) -> list[tuple[float, float, float]]:
    """The parts of [a, b] that stay, each with the crossfade (seconds) of the join before it
    (0 for the first part, which starts with the bar itself)."""
    out: list[tuple[float, float, float]] = []
    cur, fade = a, 0.0
    for w in words:
        if w["t1"] <= cur or w["t0"] >= b:
            continue
        if w["t0"] > cur + 1e-6:
            out.append((cur, w["t0"], fade))
        cur, fade = max(cur, w["t1"]), float(w["fade"])
    if b > cur + 1e-6:
        out.append((cur, b, fade))
    return [p for p in out if p[1] - p[0] > 1e-4]


# ----------------------------------------------------------------------------- one voice silenced
def clean_mutes(mutes, duration: float) -> list[dict]:
    """The parts where the user silenced one voice: [{"t0", "t1", "voice": "lead"|"back", "fade"}],
    inside the song, at least 50 ms, sorted; parts of the same voice that overlap become one."""
    items: list[dict] = []
    for m in (mutes if isinstance(mutes, list) else [])[:MAX_WORDS]:
        try:
            a, b = float(m["t0"]), float(m["t1"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(a) and math.isfinite(b)) or m.get("voice") not in VOICES:
            continue
        a, b = max(0.0, min(a, b)), min(float(duration), max(a, b))
        if b - a < 0.05:
            continue
        try:
            fade = float(m.get("fade") or 0.03)
        except (TypeError, ValueError):
            fade = 0.03
        fade = min(0.2, max(0.005, fade if math.isfinite(fade) else 0.03))
        items.append({"t0": round(a, 4), "t1": round(b, 4), "voice": m["voice"], "fade": round(fade, 4)})
    items.sort(key=lambda m: (m["voice"], m["t0"]))
    out: list[dict] = []
    for m in items:
        if out and out[-1]["voice"] == m["voice"] and m["t0"] <= out[-1]["t1"]:
            out[-1]["t1"] = max(out[-1]["t1"], m["t1"])
        else:
            out.append(m)
    out.sort(key=lambda m: (m["t0"], m["voice"]))
    return out


def mute_weight(n: int, sr: int, mutes: list[dict], voice: str) -> np.ndarray:
    """How much of ``voice`` is taken away at each sample (0 = kept, 1 = silent), with soft edges."""
    w = np.zeros(n, np.float32)
    for m in mutes:
        if m["voice"] != voice:
            continue
        f = m["fade"]
        i0, i1 = int(round((m["t0"] - f / 2) * sr)), int(round((m["t1"] + f / 2) * sr))
        i0, i1 = max(0, i0), min(n, i1)
        if i1 <= i0:
            continue
        seg = np.ones(i1 - i0, np.float32)
        k = max(1, min(int(round(f * sr)), (i1 - i0) // 2))
        ramp = np.sin(np.linspace(0, np.pi / 2, k, dtype=np.float32)) ** 2
        seg[:k] = np.minimum(seg[:k], ramp)
        seg[-k:] = np.minimum(seg[-k:], ramp[::-1])
        w[i0:i1] = np.maximum(w[i0:i1], seg)
    return w


def apply_mutes(voc: np.ndarray, lead: np.ndarray, mutes: list[dict], sr: int) -> tuple[np.ndarray, np.ndarray]:
    """The whole voice and the lead singer alone, with the user's silenced parts taken out. The
    group is the rest of the voice, so silencing it leaves the lead singer alone there."""
    if not mutes:
        return voc, lead
    n = voc.shape[1]
    wl = mute_weight(n, sr, mutes, "lead")[None, :]
    wb = mute_weight(n, sr, mutes, "back")[None, :]
    back = voc - lead
    lead2 = lead * (1.0 - wl)
    return (lead2 + back * (1.0 - wb)).astype(np.float32), lead2.astype(np.float32)


# ----------------------------------------------------------------------------- finding the cut
def envelope(job_dir: Path) -> np.ndarray:
    """The voice's loudness every 5 ms (leftover music in long pauses removed), cached."""
    from . import audio_io, config, renderer

    p = job_dir / "voice_env.npy"
    if p.exists():
        return np.load(p)
    import json

    an = json.loads((job_dir / "analysis.json").read_text(encoding="utf-8"))
    v = audio_io.load(job_dir / "vocals_src.flac")
    m = np.abs(v).mean(axis=0) * renderer.gate_envelope(an, v.shape[1])
    hop = int(round(HOP * config.SR))
    n = len(m) // hop
    env = np.sqrt(np.mean((m[: n * hop].reshape(n, hop)) ** 2, axis=1)).astype(np.float32)
    np.save(p, env)
    return env


def beat_list(an: dict) -> np.ndarray:
    return np.array(sorted({round(float(t), 4) for b in an["bars"] for t in b["beats"]}), float)


def refine(env: np.ndarray, beats: np.ndarray, a0: float, b0: float, soft: str = "auto",
           duration: float | None = None) -> dict:
    """The cut for a part the user selected: its edges moved to the quietest moment nearby, then
    made a whole number of beats inside the quiet around it when that is possible ("beat"),
    otherwise the word alone ("exact"). With the crossfade the join needs."""
    soft = soft if soft in SOFT else "auto"
    n = len(env)
    dur = float(duration) if duration else n * HOP
    a0, b0 = max(0.0, min(a0, b0)), min(dur, max(a0, b0))
    fr = lambda t: int(min(n - 1, max(0, round(t / HOP))))  # noqa: E731
    voiced = env[env > 1e-5]
    ref = float(np.percentile(voiced, 95)) if len(voiced) else 1.0
    quiet = 0.1 * ref

    def quietest(t: float, lo: float, hi: float) -> float:
        i0, i1 = fr(max(0.0, t - lo)), fr(min(dur, t + hi))
        if i1 <= i0:
            return t
        seg = env[i0: i1 + 1]
        # the quietest moment, the one nearest the user's edge among the nearly quietest
        m = float(seg.min())
        near = np.flatnonzero(seg <= m + 0.02 * ref)
        k = near[np.argmin(np.abs(near + i0 - t / HOP))]
        return (i0 + int(k)) * HOP

    a = quietest(a0, 0.06, min(0.06, (b0 - a0) / 3))
    b = quietest(b0, min(0.06, (b0 - a0) / 3), 0.06)
    if b - a < 0.05:
        a, b = a0, b0

    def run(t: float, step: int, limit: float) -> float:
        """How far from t the voice stays quiet, going left (-1) or right (+1), at most ``limit``."""
        i, k, lim = fr(t), 0, int(limit / HOP)
        while k < lim and 0 <= i + step * (k + 1) < n and env[i + step * (k + 1)] < quiet:
            k += 1
        return k * HOP

    L = b - a
    near = beats[(beats > a - 6) & (beats < b + 6)] if len(beats) else beats
    P = float(np.median(np.diff(near))) if len(near) >= 3 else (float(np.median(np.diff(beats))) if len(beats) >= 3 else 0.0)
    mode, best = "exact", None
    if P > 0.15:
        ext_l, ext_r = run(a, -1, P), run(b, +1, P)
        in_l, in_r = run(a, +1, L / 2), run(b, -1, L / 2)
        for k in sorted({max(1, math.floor(L / P)), max(1, math.ceil(L / P))}):
            d = k * P - L
            if d >= 0:
                if ext_l + ext_r + 1e-9 < d:
                    continue
                left = min(ext_l, max(d / 2, d - ext_r))
                cand = (a - left, b + (d - left))
            else:
                d2 = -d
                if in_l + in_r + 1e-9 < d2:
                    continue
                left = min(in_l, max(d2 / 2, d2 - in_r))
                cand = (a + left, b - (d2 - left))
            if cand[1] - cand[0] >= 0.05 and (best is None or abs(d) < best[0]):
                best = (abs(d), cand)
        if best is not None:
            mode, (a, b) = "beat", best[1]
    a, b = max(0.0, a), min(dur, b)
    return {"t0": round(a, 4), "t1": round(b, 4), "mode": mode, "soft": soft,
            "fade": round(fade_for(env, a, b, soft, ref), 4), "raw": [round(a0, 3), round(b0, 3)],
            "beat": round(P, 3) if P else None}


def fade_for(env: np.ndarray, a: float, b: float, soft: str, ref: float | None = None) -> float:
    """The crossfade of a join: very short where both sides are quiet, longer and softer where the
    join falls inside a held sound."""
    n = len(env)
    if ref is None:
        voiced = env[env > 1e-5]
        ref = float(np.percentile(voiced, 95)) if len(voiced) else 1.0
    fr = lambda t: int(min(n - 1, max(0, round(t / HOP))))  # noqa: E731
    lv = max(float(env[fr(a - 0.02): fr(a) + 1].max(initial=0.0)), float(env[fr(b): fr(b + 0.02) + 1].max(initial=0.0))) / (ref + 1e-9)
    base = 0.015 if lv < 0.05 else (0.04 if lv < 0.2 else 0.08)
    return min(0.3, base * SOFT.get(soft, 1.0))
