"""Turns a plan into audio: output timeline, daf + clap tracks, cleaned vocals, final mix."""
from __future__ import annotations

import math

import numpy as np
import pyloudnorm as pyln
import scipy.ndimage as ndi
from pedalboard import HighpassFilter, Pedalboard

from . import arranger, config, groove, kits, library
from . import words as wordcut

SR = config.SR
LEVEL_GAIN = {1: 0.72, 2: 0.86, 3: 1.0}  # a steady daf: calm is sparser, not much quieter
TAIL_SECONDS = 2.5
DEFAULT_BALANCE = {"daf": -2.5, "claps": -7.5}  # LU relative to the vocals


# ----------------------------------------------------------------------------- timeline
def build_timeline(an: dict, plan: dict) -> tuple[list[dict], float]:
    bars = an["bars"]
    meter = an["meter"]
    kept = [pb for pb in plan["bars"] if pb["keep"]]
    # words the user took out: a bar loses the part of the word inside it (and the beats there)
    words = wordcut.clean((plan.get("settings") or {}).get("words"), an["duration"])
    tl: list[dict] = []
    cur = 0.0
    # the added daf intro goes right before the song (after a clip opening the user chose to keep)
    song0 = next((k for k, pb in enumerate(kept) if pb.get("role") != "edge"), None)
    for k_pb, pb in enumerate(kept):
        if k_pb == song0 and plan.get("intro_bars"):
            first = bars[pb["i"]]
            L = first["t1"] - first["t0"]
            lv = plan.get("intro_level") or pb["level"] or 2
            roll = pb["level"] > 0  # no roll when the song opens without daf (a mawwal)
            for k in range(plan["intro_bars"]):
                tl.append({"src": None, "src_t0": None, "src_t1": None, "t0": cur, "L": L,
                           "beats_rel": list(np.linspace(0, L, meter + 1)[:-1]), "level": lv, "claps": False,
                           "fill": roll and k == plan["intro_bars"] - 1, "role": "intro", "section": "added",
                           "variant": 0, "ppos": k, "busy": False})
                cur += L
        b = bars[pb["i"]]
        L = b["t1"] - b["t0"]
        beats_rel = [x - b["t0"] for x in b["beats"]]
        parts = [(b["t0"], b["t1"], 0.0)]
        full = len(beats_rel)  # a bar made shorter by a removed word keeps its pattern's length
        src_time = False
        if words:
            parts = wordcut.pieces(b["t0"], b["t1"], words)
            if not parts:
                continue  # the whole bar was inside a removed word
            if len(parts) > 1 or parts[0][0] > b["t0"] or parts[0][1] < b["t1"]:
                # a word cut off the beat: the strokes keep their own moments of the song
                src_time = any(w["mode"] == "exact" and w["t1"] > b["t0"] and w["t0"] < b["t1"] for w in words)
                beats_rel, off = [], 0.0
                for p0, p1, _ in parts:
                    beats_rel += [off + x - p0 for x in b["beats"] if p0 - 1e-6 <= x < p1 - 1e-6]
                    off += p1 - p0
                L = off
                full = max(len(b["beats"]), 1)
                beats_rel = beats_rel or [0.0]
        tl.append({"src": pb["i"], "src_t0": b["t0"], "src_t1": b["t1"], "t0": cur, "L": L,
                   "beats_rel": beats_rel, "meter_full": full, "pieces": parts,
                   **({"src_time": True, "src_beats": [x - b["t0"] for x in b["beats"]], "src_L": b["t1"] - b["t0"]}
                      if src_time else {}),
                   "level": pb["level"], "claps": pb["claps"],
                   "fill": pb["fill"], "role": pb["role"], "section": pb["section"],
                   "variant": pb.get("variant", 0), "ppos": pb.get("ppos", 0), "busy": pb.get("busy", False)})
        cur += L
    # the last bar may run past the end of the song: stop the timeline shortly after the audio ends
    return tl, cur


def source_to_output_map(tl: list[dict]) -> list[list[float]]:
    """[[src_t0, src_t1, out_t0], ...] contiguous runs (for video cutting and the UI). A run that
    starts where a removed word ends carries a 4th value: the crossfade (seconds) of that join."""
    runs: list[list[float]] = []
    for bar in tl:
        if bar["src"] is None:
            continue
        o = bar["t0"]
        for p0, p1, fade in bar.get("pieces") or [(bar["src_t0"], bar["src_t1"], 0.0)]:
            if runs and abs(runs[-1][1] - p0) < 1e-6:
                runs[-1][1] = p1
            else:
                runs.append([p0, p1, o] + ([round(float(fade), 4)] if fade > 0 and runs else []))
            o += p1 - p0
    return runs


# ----------------------------------------------------------------------------- vocals
def gate_envelope(an: dict, n: int) -> np.ndarray:
    """1 where someone sings, 0 in long pauses (removes leftover music in the silences)."""
    segs = an.get("vocal_segments") or []
    g = np.zeros(n, np.float32)
    if not segs:
        return np.ones(n, np.float32)
    for a, b in segs:
        g[int(max(0.0, a - 0.08) * SR): int(min(n / SR, b + 0.4) * SR)] = 1.0
    # never gate short pauses
    on = g > 0.5
    d = np.diff(np.concatenate([[1], on.astype(np.int8), [1]]))
    starts, ends = np.flatnonzero(d == -1), np.flatnonzero(d == 1)
    for a, b in zip(starts, ends):
        if (b - a) < 0.8 * SR:
            g[a:b] = 1.0
    return ndi.uniform_filter1d(g, size=int(0.06 * SR)).astype(np.float32)


def assemble_vocals(voc: np.ndarray, an: dict, tl: list[dict], n_out: int, gate: bool = True) -> np.ndarray:
    return assemble_runs(voc, an, source_to_output_map(tl), n_out, gate=gate)


def assemble_runs(voc: np.ndarray, an: dict, runs: list, n_out: int, gate: bool = True) -> np.ndarray:
    """The voice on the new song's time line: ``runs`` = [[src_t0, src_t1, out_t0(, crossfade)], ...].
    Where a removed word was, the two sides overlap in an equal-power crossfade centred on the join;
    any other cut fades out and in over 12 ms."""
    v = voc * gate_envelope(an, voc.shape[1])[None, :] if gate else voc
    out = np.zeros((2, n_out), np.float32)
    fade = int(0.012 * SR)
    xf = [float(r[3]) if len(r) > 3 else 0.0 for r in runs]
    for idx, r in enumerate(runs):
        a, b, o = r[0], r[1], r[2]
        xin = xf[idx]
        xout = xf[idx + 1] if idx + 1 < len(runs) else 0.0
        sa, sb = int(round((a - xin / 2) * SR)), int(round((b + xout / 2) * SR))
        oa = int(round((o - xin / 2) * SR))
        seg = np.zeros((2, max(0, sb - sa)), np.float32)
        lo, hi = max(sa, 0), min(sb, v.shape[1])
        if hi > lo:
            seg[:, lo - sa: hi - sa] = v[:, lo:hi]
        nin, nout = int(round(xin * SR)), int(round(xout * SR))
        if nin and seg.shape[1] > nin + nout:
            seg[:, :nin] *= np.sin(np.linspace(0, np.pi / 2, nin))
        elif idx > 0 and seg.shape[1] > 2 * fade:
            seg[:, :fade] *= np.linspace(0, 1, fade)
        if nout and seg.shape[1] > nin + nout:
            seg[:, -nout:] *= np.cos(np.linspace(0, np.pi / 2, nout))
        elif idx < len(runs) - 1 and seg.shape[1] > 2 * fade:
            seg[:, -fade:] *= np.linspace(1, 0, fade)
        skip = max(0, -oa)
        oa = max(0, oa)
        end = min(n_out, oa + seg.shape[1] - skip)
        if end > oa:
            out[:, oa:end] += seg[:, skip: skip + end - oa]
    return out


# ----------------------------------------------------------------------------- percussion
def _pan(y: np.ndarray, pan: float) -> np.ndarray:
    if abs(pan) < 1e-3:
        return y
    l = math.cos((pan + 1) * math.pi / 4) * math.sqrt(2)
    r = math.sin((pan + 1) * math.pi / 4) * math.sqrt(2)
    return np.vstack([y[0] * l, y[1] * r])


def _place(buf: np.ndarray, sample: np.ndarray, t: float, amp: float, pan: float = 0.0):
    i0 = int(round(t * SR))
    if i0 >= buf.shape[1] or amp <= 0:
        return
    y = _pan(sample, pan)
    a = max(0, i0)
    skip = a - i0
    n = min(y.shape[1] - skip, buf.shape[1] - a)
    if n > 0:
        buf[:, a:a + n] += amp * y[:, skip:skip + n]


JOIN_GUARD = 0.07  # no stroke this soon after a join: the stroke before it would sound doubled


def _src_hit_time(bar: dict, step: float, steps: int) -> float | None:
    """A bar with a word cut off the beat: the step's moment in the song's own bar, then where that
    moment went (None inside the removed word, or right after the join)."""
    sb = list(bar["src_beats"]) or [0.0]
    nb, Ls = len(sb), bar["src_L"]
    pos = step / (steps / 4) * (nb / 4)
    k = int(math.floor(pos))
    edges = sb + [Ls]
    if k < 0:
        s = pos * (edges[1] - edges[0])
    elif k >= nb:
        s = Ls + (pos - nb) * (edges[-1] - edges[-2])
    else:
        s = edges[k] + (pos - k) * (edges[k + 1] - edges[k])
    src = bar["src_t0"] + s
    pieces = bar["pieces"]
    off = 0.0
    for i, (p0, p1, _) in enumerate(pieces):
        first_edge = i == 0 and p0 <= bar["src_t0"] + 1e-6
        last_edge = i == len(pieces) - 1 and p1 >= bar["src_t1"] - 1e-6
        if (p0 - 1e-6 <= src < p1) or (first_edge and src < p0) or (last_edge and src >= p1):
            if i > 0 and src - p0 < JOIN_GUARD:
                return None
            return bar["t0"] + off + (src - p0)
        off += p1 - p0
    return None


def _hit_time(bar: dict, step: float, steps: int) -> float | None:
    """When a step of the pattern falls in this bar. A bar a removed word made a few beats shorter
    plays the pattern up to where it ends (None for the steps past it)."""
    if bar.get("src_time"):
        return _src_hit_time(bar, step, steps)
    nb = len(bar["beats_rel"])
    meter = max(nb, int(bar.get("meter_full") or nb))
    pos = step / (steps / 4) * (meter / 4)
    k = int(math.floor(pos))
    frac = pos - k
    if nb < meter:
        if k >= nb:
            return None
        meter = nb
    edges = list(bar["beats_rel"]) + [bar["L"]]
    if k < 0:
        return bar["t0"] + pos * (edges[1] - edges[0])
    if k >= meter:
        return bar["t0"] + bar["L"] + (pos - meter) * (edges[-1] - edges[-2])
    return bar["t0"] + edges[k] + frac * (edges[k + 1] - edges[k])


def bar_pattern(bar: dict, gset: dict) -> dict:
    """The bar's pattern: the groove at the bar's level, or one of its answers / turns (a0, t1…)."""
    lv = max(1, min(3, bar["level"]))
    v = bar.get("variant") or 0
    if isinstance(v, str) and len(v) == 2 and v[0] in "at" and v[1].isdigit():
        lst = (gset.get("answer" if v[0] == "a" else "turn") or {}).get(lv) or []
        if lst:
            return lst[int(v[1]) % len(lst)]
    return gset[lv]


def bar_hits(bar: dict, gset: dict) -> tuple[list, int]:
    """Hits for one output bar: the song's groove at the bar's level (+ variation, + roll, + claps)."""
    lv = max(1, min(3, bar["level"]))
    pat = bar_pattern(bar, gset)
    steps = pat["steps"]
    hits = [list(h) for h in pat["hits"] if h[1] != "clap"]
    if bar["fill"]:
        half = steps // 2
        hits = [h for h in hits if h[0] < half] + [list(h) for h in gset["fill"]["hits"] if h[0] >= half]
    if bar.get("busy"):
        hits = [h for h in hits if h[2] >= 0.38 or h[1] == "dum"]
    if bar["claps"]:
        cv = {1: 0.7, 2: 0.85, 3: 1.0}[lv]
        hits += [[st, "clap", round(v * cv, 3), o] for st, _, v, o in gset["claps"]]
    return hits, steps


def render_percussion(tl: list[dict], plan: dict, lib: dict, n_out: int, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    fam = library.family(lib, plan["family"]) or lib["builtin"][0]
    gset = arranger.groove_set(fam)
    sad = (plan.get("mood") or (plan.get("settings") or {}).get("mood")) == "sad"
    if sad and tl:
        # a sad song: a few soft strokes of the same groove, steady on the beats
        gset = groove.sad_groove(gset, float(np.median([b["L"] for b in tl])))
    meta = library.kit_meta(lib, plan["kit"]) or library.kit_meta(lib, library.default_kit(lib) or "")
    kit = dict(kits.load_kit(meta, library.kit_meta(lib, library.clap_kit(lib) or "")))
    # the claps come from a clap sound: real hand claps only, with no daf stroke under them
    cset = {c["id"]: c for c in lib.get("claps") or []}.get(plan.get("clap_set") or "") or library.clap_set(lib, None, meta)
    own_claps = kits.load_claps(cset)
    if own_claps:
        kit["clap"] = own_claps
    rng = np.random.default_rng(seed)
    daf = np.zeros((2, n_out), np.float32)
    claps = np.zeros((2, n_out), np.float32)
    tak_pan = 1.0
    soul = (plan.get("settings") or {}).get("variation") != "steady"
    # soul: the strokes of the kit that sound like its main one (the same daf, hit the same way),
    # used in turn like a player's hands; steady: the same one or two strokes all song long
    group = {cls: kits.close_strokes(kit[cls]) for cls in ("dum", "tak")}
    # the same people clapping in the same room: more takes in turn sound like real hands, not a loop
    group["clap"] = kits.close_strokes(kit["clap"], n=6, tol=0.3)
    used = {"dum": 0, "tak": 0, "clap": 0}

    def choose(cls: str, vel: float, step: int, bar: dict) -> dict:
        lst = kit[cls]
        if not soul:
            if len(lst) == 1 or vel >= 0.6:
                return lst[0]
            return lst[1] if step % 2 else lst[0]
        grp = group[cls]
        if len(grp) == 1 or (step == 0 and bar.get("ppos", 0) % 4 == 0):
            return grp[0]  # the phrase's downbeat: the kit's main stroke
        if vel < 0.6:
            return grp[step % len(grp)]
        used[cls] += 1
        return grp[used[cls] % len(grp)]

    def phrasing(bar: dict, step: int, steps: int, cls: str) -> float:
        """How a player leans into the phrase, in volume only: the phrase's first downbeat a little
        stronger, the half-phrase a touch, and a turn growing toward the next phrase."""
        if not soul:
            return 1.0
        g = 1.0
        if step == 0 and cls == "dum":
            p = bar.get("ppos", 0)
            g = 1.07 if p % 8 == 0 else (1.03 if p % 4 == 0 else 1.0)
        v = bar.get("variant")
        half = steps // 2
        if isinstance(v, str) and v.startswith("t") and step >= half:
            g *= 1.0 + 0.08 * (step - half) / half
        return g

    prev_lv = 0
    since = 0  # bars since the daf came in (a sad song: it comes in softly, in volume only)
    for bar in tl:
        lv = bar["level"]
        if lv <= 0:
            if prev_lv > 0:
                # the daf stops here (mawwal / the original rests): close the phrase on the downbeat
                if sad:
                    _place(daf, kit["dum"][0]["y"], bar["t0"], 0.5 * LEVEL_GAIN.get(prev_lv, 0.86))
                else:
                    _place(daf, kit["dum"][0]["y"], bar["t0"], 0.85 * LEVEL_GAIN.get(prev_lv, 0.86))
                    _place(daf, kit["tak"][0]["y"], bar["t0"] + 0.004, 0.55 * LEVEL_GAIN.get(prev_lv, 0.86))
            prev_lv = lv
            since = 0
            continue
        prev_lv = lv
        hits, steps = bar_hits(bar, gset)
        lg = LEVEL_GAIN.get(lv, 0.86)
        if sad:
            lg *= (0.6, 0.78, 0.9)[since] if since < 3 else 1.0
        since += 1
        for step, cls, vel, off in hits:
            if not kit[cls]:
                continue  # no real recording of this stroke: it is left out, never made up
            t = _hit_time(bar, step + off * 0.8, steps)
            if t is None:
                continue
            jitter = float(np.clip(rng.normal(0, 0.002), -0.005, 0.005))
            if step == 0 and cls == "dum":
                jitter *= 0.4
            v = float(vel) * float(rng.uniform(0.97, 1.03)) * phrasing(bar, step, steps, cls)
            s = choose(cls, v, step, bar)
            amp = (v ** 1.3) * lg * (10 ** (s["gain"] * 0.5 / 20))
            if cls == "clap":
                # a second take of other hands a moment later, never the same take twice
                g = group["clap"]
                k = next((i for i, x in enumerate(g) if x is s), None)
                others = [x for x in kit["clap"] if x is not s]
                s2 = g[(k + 1) % len(g)] if k is not None and len(g) > 1 else (others[0] if others else None)
                _place(claps, s["y"], t + jitter, amp * 0.85, pan=-0.25)
                if s2 is not None:
                    _place(claps, s2["y"], t + jitter + 0.011, amp * 0.55, pan=0.3)
            elif cls == "tak":
                tak_pan = -tak_pan
                _place(daf, s["y"], t + jitter, amp, pan=0.1 * tak_pan)
            else:
                _place(daf, s["y"], t + jitter, amp)

    # final hit (قفلة) right after the last kept bar, if the daf was still playing
    if tl and tl[-1]["level"] > 0:
        last = tl[-1]
        t_end = last["t0"] + last["L"]
        if t_end < n_out / SR and sad:
            _place(daf, kit["dum"][0]["y"], t_end, 0.6)  # a sad song ends on one soft dum
        elif t_end < n_out / SR:
            _place(daf, kit["dum"][0]["y"], t_end, 1.0)
            _place(daf, kit["tak"][0]["y"], t_end + 0.004, 0.7)
            if kit["clap"] and (last["claps"] or any(b["claps"] for b in tl[-4:])):
                _place(claps, kit["clap"][0]["y"], t_end, 0.9, pan=-0.2)
                _place(claps, kit["clap"][-1]["y"], t_end + 0.012, 0.6, pan=0.25)
    return daf, claps


# ----------------------------------------------------------------------------- mixing
_meter: dict[int, pyln.Meter] = {}


def lufs(y: np.ndarray) -> float:
    m = _meter.setdefault(SR, pyln.Meter(SR))
    if y.shape[1] < SR // 2 or not np.any(y):
        return -70.0
    v = m.integrated_loudness(y.T.astype(np.float64))
    return float(v) if np.isfinite(v) else -70.0


def process_buses(voc: np.ndarray, daf: np.ndarray, claps: np.ndarray,
                  balance: dict | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    """Balance daf and claps against the vocals (stems at 0 dB = default mix).

    The daf and the claps stay exactly as recorded: no reverb, no compression, no EQ, no
    effect of any kind -- only their volume is set. The vocals only lose the sub-bass rumble
    (below 70 Hz) that separation can leave behind from the removed music.
    """
    voc = Pedalboard([HighpassFilter(cutoff_frequency_hz=70)])(voc, SR)
    lv = lufs(voc)
    daf, claps, info = balance_percussion(daf, claps, lv, balance)
    return voc.astype(np.float32), daf, claps, {"vocals_lufs": round(lv, 1), **info}


def balance_percussion(daf: np.ndarray, claps: np.ndarray, vocals_lufs: float,
                       balance: dict | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    """The daf and the claps set against the vocals' loudness (volume only)."""
    ref = vocals_lufs if vocals_lufs > -60 else -20.0
    info = {}
    for name, y in (("daf", daf), ("claps", claps)):
        ly = lufs(y)
        if ly > -60:
            g = 10 ** ((ref + (balance or DEFAULT_BALANCE).get(name, DEFAULT_BALANCE[name]) - ly) / 20)
            y *= g
        info[f"{name}_lufs"] = round(ly, 1)
    return daf.astype(np.float32), claps.astype(np.float32), info


def limit(x: np.ndarray, ceiling_db: float = -1.0, lookahead_ms: float = 3.0, release_ms: float = 90.0) -> np.ndarray:
    """Transparent look-ahead peak limiter (no makeup gain, no colouring)."""
    ceil = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(axis=0)
    if peak.max() <= ceil:
        return x
    r = 1.0 - np.minimum(1.0, ceil / np.maximum(peak, 1e-9))  # needed reduction 0..1
    la = max(1, int(lookahead_ms * SR / 1000))
    r = ndi.maximum_filter1d(r, size=2 * la + 1)
    a = math.exp(-1.0 / (release_ms * SR / 1000))
    from scipy.signal import lfilter

    rel = lfilter([1 - a], [1, -a], r)
    r = np.maximum(r, rel)
    r = ndi.uniform_filter1d(r, size=la)
    r = ndi.maximum_filter1d(r, size=la)  # smoothing must never undercut a peak
    y = x * (1.0 - r)[None, :]
    return np.clip(y, -ceil, ceil).astype(np.float32)


def master(voc: np.ndarray, daf: np.ndarray, claps: np.ndarray, gains_db: dict | None = None,
           target_lufs: float = -14.0, lead: np.ndarray | None = None, back: np.ndarray | None = None) -> np.ndarray:
    """The final mix with the user's volumes (dB; -60 or lower = removed). With the ``lead`` singer and
    his group (``back``) apart, each has its own volume (``vocals`` then sets both)."""
    g = {"vocals": 0.0, "lead": 0.0, "back": 0.0, "daf": 0.0, "claps": 0.0}
    g.update({k: float(v) for k, v in (gains_db or {}).items() if k in g})
    lin = {k: (0.0 if v <= -60 else 10 ** (v / 20)) for k, v in g.items()}
    if lead is not None and back is not None:
        voice = (lead * lin["lead"] + back * lin["back"]) * lin["vocals"]
    else:
        voice = voc * lin["vocals"]
    mix = voice + daf * lin["daf"] + claps * lin["claps"]
    if not np.any(mix):
        return mix.astype(np.float32)
    loud = lufs(mix)
    if loud > -60:
        mix = mix * 10 ** (float(np.clip(target_lufs - loud, -18, 18)) / 20)
    return limit(mix.astype(np.float32), -1.0)


def lead_for_result(lead_src: np.ndarray, an: dict, runs: list, n_out: int, gate: bool = True) -> np.ndarray:
    """The lead singer alone on a finished song's time line (its stored ``runs``), made exactly as
    render() makes it: the same cuts, fades, gate and high-pass as the vocals, so the group is
    simply vocals - lead. The daf and the claps are not touched."""
    lead = assemble_runs(lead_src, an, runs, n_out, gate=gate)
    return Pedalboard([HighpassFilter(cutoff_frequency_hz=70)])(lead, SR).astype(np.float32)


def render(an: dict, plan: dict, vocals_src: np.ndarray, lib: dict, gate: bool = True,
           lead_src: np.ndarray | None = None) -> dict:
    """The new song. With ``lead_src`` (the lead singer alone, in the song's own time) the result
    also has the lead and his group (the rest of the voice) apart: ``vocals = lead + back``."""
    tl, total = build_timeline(an, plan)
    n_out = int(math.ceil((total + TAIL_SECONDS) * SR))
    voc = assemble_vocals(vocals_src, an, tl, n_out, gate=gate)
    lead = assemble_vocals(lead_src, an, tl, n_out, gate=gate) if lead_src is not None else None
    daf, claps = render_percussion(tl, plan, lib, n_out)
    voc, daf, claps, info = process_buses(voc, daf, claps, plan.get("balance"))
    out = {"timeline": tl, "duration": total, "vocals": voc, "daf": daf, "claps": claps,
           "runs": source_to_output_map(tl), "loudness": info}
    if lead is not None:
        lead = Pedalboard([HighpassFilter(cutoff_frequency_hz=70)])(lead, SR).astype(np.float32)  # as the vocals
        out["lead"] = lead
        out["back"] = (voc - lead).astype(np.float32)
    # no silence at the end: the song stops once the last sound (the last word, the final stroke ringing
    # out) has died away
    n_end = end_of_sound([out[k] for k in ("vocals", "daf", "claps")])
    for k in ("vocals", "daf", "claps", "lead", "back"):
        if k in out:
            out[k] = out[k][:, :n_end]
    return out


def end_of_sound(parts: list[np.ndarray], floor_db: float = -55.0, keep: float = 0.3) -> int:
    """Where the song really ends: the last moment anything is heard (above ``floor_db`` under its
    loudest moments), and ``keep`` seconds after it so nothing is cut short."""
    n = max(p.shape[1] for p in parts)
    mix = np.zeros(n, np.float32)
    for p in parts:
        mix[: p.shape[1]] += np.abs(p).max(axis=0)
    hop = int(0.01 * SR)
    m = len(mix) // hop
    if m == 0:
        return n
    fr = mix[: m * hop].reshape(m, hop).max(axis=1)
    ref = float(np.percentile(fr, 99)) or 1.0
    heard = np.flatnonzero(fr > ref * 10 ** (floor_db / 20))
    if not len(heard):
        return n
    return int(min(n, (heard[-1] + 1) * hop + keep * SR))
