"""Daf strokes, rhythm patterns and the built-in rhythm encyclopedia.

A *pattern* is one bar of hits on a step grid:
    {"steps": 16 | 12, "hits": [[step, "dum"|"tak"|"clap", velocity 0..1, offset_in_steps], ...]}
16 steps = 4 beats x 4 (straight feel), 12 steps = 4 beats x 3 (triplet / 6-8 feel).
"""
from __future__ import annotations

import copy

import librosa
import numpy as np

CLASSES = ("dum", "tak", "clap")

# ----------------------------------------------------------------------------- stroke detection

def detect_strokes(perc: np.ndarray, sr: int) -> dict:
    """Find every stroke in a percussion stem and classify it as dum / tak / clap.

    Returns dict with arrays: t (s), cls (0 dum, 1 tak, 2 clap), vel (0..1), also_clap (bool),
    and per-stroke features (low, mid, high, centroid, flatness, peak).
    """
    y = perc.mean(axis=0) if perc.ndim == 2 else perc
    oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=128)
    ons = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=128, units="samples",
                                     backtrack=True, delta=0.05, wait=8)
    W = int(0.06 * sr)
    nfft = 4096
    freqs = np.fft.rfftfreq(nfft, 1 / sr)
    win = np.hanning(W)
    rows, keep = [], []
    for o in ons:
        # backtracking lands slightly before the attack: search the true peak in the next 25 ms
        seg = y[o:o + W]
        if len(seg) < W:
            continue
        mag = np.abs(np.fft.rfft(seg * win, nfft))
        pw = mag**2
        tot = pw.sum() + 1e-12
        band = pw[(freqs > 500) & (freqs < 8000)] + 1e-12
        rows.append([
            pw[freqs < 200].sum() / tot,
            pw[(freqs >= 200) & (freqs < 1500)].sum() / tot,
            pw[freqs >= 1500].sum() / tot,
            (freqs * mag).sum() / (mag.sum() + 1e-12),
            float(np.exp(np.mean(np.log(band))) / np.mean(band)),
            float(np.abs(seg).max()),
        ])
        keep.append(o)
    if not rows:
        return {"t": np.zeros(0), "cls": np.zeros(0, int), "vel": np.zeros(0), "also_clap": np.zeros(0, bool),
                "feat": np.zeros((0, 6)), "samples": np.zeros(0, int)}
    F = np.asarray(rows)
    low, mid, high, cen, flat, peak = F.T
    cls = np.ones(len(F), int)  # tak by default
    cls[low >= 0.45] = 0
    clap_like = (high >= 0.33) & (flat >= 0.12) & (low < 0.45)
    # adapt the dum / tak split to this drum's size (a small daf has less sub-bass)
    nc = ~clap_like
    if nc.sum() >= 24:
        from sklearn.cluster import KMeans

        X = np.column_stack([low[nc], np.log(cen[nc] + 1.0)])
        Xs = (X - X.mean(0)) / (X.std(0) + 1e-9)
        lab = KMeans(2, n_init=5, random_state=0).fit_predict(Xs)
        lows = [low[nc][lab == j].mean() if (lab == j).any() else 0.0 for j in (0, 1)]
        dj = int(np.argmax(lows))
        if lows[dj] - lows[1 - dj] > 0.15 and lows[dj] > 0.22:
            sub = np.where(lab == dj, 0, 1)
            cls[np.flatnonzero(nc)] = sub
    cls[clap_like] = 2
    # a dum that also carries a strong noisy top end = dum + clap played together
    also_clap = (cls == 0) & (high >= 0.22) & (flat >= 0.14)
    vel = np.zeros(len(F))
    for c in range(3):
        m = cls == c
        if m.any():
            ref = np.percentile(peak[m], 95) + 1e-9
            vel[m] = np.clip(peak[m] / ref, 0.05, 1.0)
    return {"t": np.asarray(keep) / sr, "cls": cls, "vel": vel, "also_clap": also_clap, "feat": F,
            "samples": np.asarray(keep)}


# ----------------------------------------------------------------------------- bar patterns

def steps_for(feel: str) -> int:
    return 12 if feel == "triplet" else 16


def bar_patterns(strokes: dict, bars_t0, bars_t1, bar_beats, steps: int) -> list[dict]:
    """Quantise strokes into one step-pattern per bar (with micro-timing offsets)."""
    meter = bar_beats.shape[1]
    spb = steps // 4
    out = [dict() for _ in range(len(bars_t0))]
    t_all = strokes["t"]
    for idx in range(len(t_all)):
        t = t_all[idx]
        i = int(np.searchsorted(bars_t0, t, side="right") - 1)
        if i < 0 or i >= len(bars_t0):
            continue
        edges = list(bar_beats[i]) + [bars_t1[i]]
        k = int(np.searchsorted(edges, t, side="right") - 1)
        k = min(max(k, 0), meter - 1)
        frac = (t - edges[k]) / max(1e-6, edges[k + 1] - edges[k])
        pos = (k + frac) * spb * (4 / meter)
        step = int(round(pos))
        off = pos - step
        bi = i
        if step >= steps:
            step -= steps
            bi = i + 1
            if bi >= len(bars_t0):
                continue
        labels = [CLASSES[strokes["cls"][idx]]]
        if strokes["also_clap"][idx]:
            labels.append("clap")
        for lab in labels:
            key = (step, lab)
            v = float(strokes["vel"][idx])
            if key not in out[bi] or out[bi][key][0] < v:
                out[bi][key] = (v, float(off))
    return [{"hits": [[s, c, round(v, 3), round(o, 3)] for (s, c), (v, o) in sorted(d.items())]} for d in out]


def best_rotation(pats: list[dict], valid, steps: int) -> int:
    """Steps to rotate so the dominant dum falls on beat 1 (beat trackers often miss the bar phase)."""
    hist = np.zeros(steps)
    for i, p in enumerate(pats):
        if valid[i]:
            for s, c, v, o in p["hits"]:
                if c == "dum" and v >= 0.4:
                    hist[s] += v
    if hist.sum() <= 0:
        return 0
    cand = range(0, steps, 2 if steps == 16 else 3)
    score = {r: hist[r] + 0.35 * hist[(r + steps // 2) % steps] for r in cand}
    best = max(score, key=score.get)
    return best if best != 0 and score[best] > 1.25 * score[0] else 0


def shift_grid(t0, t1, bb, r: int, steps: int):
    """Move every bar start forward by ``r`` steps (keeps bar count - 1)."""
    if r == 0:
        return t0, t1, bb
    meter = bb.shape[1]
    beats = np.concatenate([bb.reshape(-1), [t1[-1]]])
    pos = r / (steps // 4) * (meter / 4)
    k, frac = int(pos), pos - int(pos)

    def at(j):
        j = min(j, len(beats) - 2)
        return beats[j] + frac * (beats[j + 1] - beats[j])

    B = len(t0) - 1
    nt0 = np.array([at(i * meter + k) for i in range(B)])
    nbb = np.array([[at(i * meter + k + m) for m in range(meter)] for i in range(B)])
    nt1 = np.append(nt0[1:], at(B * meter + k))
    return nt0, nt1, nbb


def _binary(p: dict, thr: float = 0.25) -> frozenset:
    return frozenset((h[0], h[1]) for h in p["hits"] if h[2] >= thr)


def density(hits) -> float:
    w = {"dum": 1.0, "tak": 0.8, "clap": 0.6}
    return float(sum(w[h[1]] * h[2] for h in hits))


def cluster_patterns(pats: list[dict], valid: np.ndarray, steps: int) -> list[dict]:
    """Group similar bars and return canonical patterns sorted by frequency."""
    items = [(i, _binary(p)) for i, p in enumerate(pats) if valid[i] and len(_binary(p)) >= 2]
    if not items:
        return []
    # exact groups first
    groups: dict[frozenset, list[int]] = {}
    for i, b in items:
        groups.setdefault(b, []).append(i)
    order = sorted(groups, key=lambda b: -len(groups[b]))
    clusters: list[tuple[frozenset, list[int]]] = []
    tol = 3 if steps == 16 else 2
    for b in order:
        for ci, (cb, members) in enumerate(clusters):
            if len(cb ^ b) <= tol:
                members.extend(groups[b])
                break
        else:
            clusters.append((b, list(groups[b])))
    result = []
    for cb, members in clusters:
        acc: dict[tuple, list] = {}
        for i in members:
            for s, c, v, o in pats[i]["hits"]:
                acc.setdefault((s, c), []).append((v, o))
        hits = []
        for (s, c), lst in sorted(acc.items()):
            if len(lst) >= max(1, 0.5 * len(members)):
                vs = np.array([x[0] for x in lst])
                os_ = np.array([x[1] for x in lst])
                hits.append([int(s), c, round(float(np.median(vs)), 3), round(float(np.median(os_)), 3)])
        if len(hits) >= 2:
            result.append({"steps": steps, "hits": hits, "count": len(members), "bars": sorted(members)})
    return result


# ----------------------------------------------------------------------------- variants

def derive_calm(p: dict) -> dict:
    """Sparser, softer version: keep dums and the main on-beat taks, drop ghost notes and claps."""
    q = copy.deepcopy(p)
    spb = q["steps"] // 4
    hits = []
    for s, c, v, o in q["hits"]:
        if c == "clap":
            continue
        if c == "dum" or (s % spb == 0 and v >= 0.45) or v >= 0.8:
            hits.append([s, c, round(v * 0.75, 3), o])
    if not any(h[1] == "dum" for h in hits):
        hits.insert(0, [0, "dum", 0.7, 0.0])
    q["hits"] = hits
    return q


def derive_sad(p: dict, n_max: int = 4) -> dict:
    """A sad song's daf: a few of the groove's own strokes, steady on the beats (the first and the
    middle of the bar first), softer, and never more than ``n_max`` in a bar.
    Built from the same rhythm and the same recorded strokes: it still sounds like it, only calmer."""
    q = copy.deepcopy(p)
    spb = q["steps"] // 4
    eighth = max(1, spb // 2)
    cand: dict[int, list] = {}
    for s, c, v, o in q["hits"]:
        if c == "clap" or v < 0.3 or s % eighth:
            continue  # no claps, no ghost notes, nothing on the sixteenths
        cur = cand.get(s)
        if cur is None or (s == 0 and c == "dum" and (cur[1] != "dum" or v > cur[2])) or \
                (v > cur[2] and not (s == 0 and cur[1] == "dum")):
            cand[s] = [s, c, v, o]
    first = cand.pop(0, None)
    if not first or first[1] != "dum":
        first = [0, "dum", max(first[2], 0.6) if first else 0.7, 0.0]  # the bar starts on a dum

    def rank(h: list) -> tuple:
        return (0 if h[0] == 2 * spb else (1 if h[0] % spb == 0 else 2), -h[2])

    hits = [first] + sorted(cand.values(), key=rank)[: max(0, n_max - 1)]
    q["hits"] = sorted([[s, c, round(v * 0.8, 3), o] for s, c, v, o in hits])
    return q


def sad_groove(gs: dict, bar_seconds: float) -> dict:
    """The groove set of a sad song: the calm level becomes the sad bar (about one soft stroke a
    second), and its answers and turns only a soft stroke or two near the end of the bar
    (the player's own additions where the recording has them): the daf keeps its soul without
    getting busy."""
    steps = gs["steps"]
    spb = steps // 4
    n_max = int(np.clip(round(bar_seconds), 2, 4))
    base = derive_sad(gs[1], n_max=n_max)
    have = {h[0] for h in base["hits"]}
    mk = {(h[0], h[1]) for h in gs[2]["hits"]}
    calm_extra = [h for h in gs[1]["hits"] if h[1] != "clap" and h[0] not in have and h[2] >= 0.2]

    def gentle(var: dict | None, n: int, start: int) -> dict:
        own = [h for h in (var or {}).get("hits", [])
               if h[1] != "clap" and h[2] >= 0.2 and (h[0], h[1]) not in mk and h[0] not in have]
        pool = [h for h in own if h[0] >= start] or [h for h in calm_extra if h[0] >= start]
        picked: list = []
        for h in sorted(pool, key=lambda h: -h[0]):
            if len(picked) < n and all(h[0] != x[0] for x in picked):
                picked.append(h)
        soft = [[s, c, round(float(np.clip(v, 0.35, 0.55)) * 0.75, 3), o] for s, c, v, o in picked]
        return {"steps": steps, "hits": sorted([list(h) for h in base["hits"]] + soft)}

    out = dict(gs)
    out[1] = base
    for kind, n, start in (("answer", 1, steps // 2), ("turn", 2, 3 * spb)):
        src = (gs.get(kind) or {}).get(2) or []
        out[kind] = {**(gs.get(kind) or {}), 1: [gentle(v, n, start) for v in src] or [gentle(None, n, start)]}
    return out


def derive_energetic(p: dict) -> dict:
    """Busier version: accent the downbeat and add soft tak ghost notes on empty off-beats."""
    q = copy.deepcopy(p)
    steps = q["steps"]
    spb = steps // 4
    taken = {h[0] for h in q["hits"]}
    hits = [[s, c, round(min(1.0, v * (1.12 if s == 0 else 1.0)), 3), o] for s, c, v, o in q["hits"]]
    sub = 2 if spb == 4 else 1  # add on 8ths (straight) or every triplet step
    for s in range(0, steps, sub if spb == 4 else 1):
        if s not in taken and s % spb != 0:
            hits.append([s, "tak", 0.32, 0.0])
    q["hits"] = sorted(hits)
    return q


def without_ghosts(p: dict, thr: float = 0.36) -> dict:
    q = copy.deepcopy(p)
    q["hits"] = [h for h in q["hits"] if h[2] >= thr or h[1] == "dum"]
    return q


def _skeleton(p: dict) -> set:
    return {(h[0], h[1]) for h in p["hits"] if h[1] != "clap"}


def coherent_levels(main: dict, candidates: list[dict]) -> dict:
    """Calm (1), main (2) and energetic (3) versions of ONE groove.

    A real pattern from the song is used for calm / energetic only when it keeps the main
    groove's skeleton (same downbeat, mostly the same strokes); otherwise the version is
    derived from the main pattern. The daf then keeps one style for the whole song and only
    its intensity changes.
    """
    km, dm = _skeleton(main), density(main["hits"])
    head = (0, "dum") in km
    calm = ener = None
    for p in sorted(candidates, key=lambda x: -x.get("count", 0)):
        if p is main or p.get("steps") != main["steps"] or p.get("count", 0) < 2:
            continue
        kp = _skeleton(p)
        if not kp or (head and (0, "dum") not in kp):
            continue
        d, inter = density(p["hits"]), len(kp & km)
        if calm is None and d < 0.85 * dm and inter >= 0.8 * len(kp):
            calm = p
        elif ener is None and d > 1.15 * dm and inter >= 0.8 * len(km):
            ener = p
    calm = dict(calm, derived=False) if calm else dict(derive_calm(main), derived=True)
    ener = dict(ener, derived=False) if ener else dict(derive_energetic(main), derived=True)
    return {"1": calm, "2": main, "3": ener}


def fill_from(main: dict) -> dict:
    """Roll on the second half of the bar, built on the song's own groove (leads into a lift)."""
    steps = main["steps"]
    half = steps // 2
    hits = [list(h) for h in main["hits"] if h[0] < half and h[1] != "clap"]
    roll = [8, 10, 12, 13, 14, 15] if steps == 16 else [6, 8, 9, 10, 11]
    dum_at_half = any(h[0] in (half, half + 1) and h[1] == "dum" for h in main["hits"])
    vels = np.linspace(0.6, 0.95, len(roll))
    for k, (st, v) in enumerate(zip(roll, vels)):
        cls = "dum" if (k == 0 and dum_at_half) else "tak"
        hits.append([st, cls, round(float(v), 3), 0.0])
    return {"steps": steps, "hits": sorted(hits)}


def clap_figure(main: dict) -> list:
    """The song's clap figure: the source rhythm's own claps, else beats 2 and 4."""
    steps = main["steps"]
    own = [[h[0], "clap", h[2], h[3]] for h in main["hits"] if h[1] == "clap"]
    if len(own) >= 2:
        return own
    return [[s, "clap", 0.85, 0.0] for s in CLAP_LAYERS[steps][2]]


# ----------------------------------------------------------------------------- soul: ordered variation
# A real daf player keeps ONE groove all song long but rarely plays the very same bar twice: a
# stroke changes colour (dum <-> tak), a soft stroke leads into the next bar, and the end of a
# phrase gets a bigger turn. The variations come from the rhythm's own recording when it has them
# (bars the player really played), else they are built by the same rules on the groove itself.
# Only which strokes are played changes: every stroke is still a real recorded daf sound.

def _nc(p: dict, thr: float = 0.25) -> frozenset:
    """The bar's strokes (step, dum/tak), claps left out."""
    return frozenset((h[0], h[1]) for h in p["hits"] if h[2] >= thr and h[1] != "clap")


def _median_hits(pats: list[dict], members: list[int]) -> list:
    acc: dict[tuple, list] = {}
    for i in members:
        for s, c, v, o in pats[i]["hits"]:
            if c != "clap":
                acc.setdefault((s, c), []).append((v, o))
    hits = []
    for (s, c), lst in sorted(acc.items()):
        if len(lst) >= max(1, 0.5 * len(members)):
            hits.append([int(s), c, round(float(np.median([x[0] for x in lst])), 3),
                         round(float(np.median([x[1] for x in lst])), 3)])
    return hits


def real_variations(pats: list[dict], valid, main: dict, steps: int) -> dict:
    """Bars the player really played around the main groove, in the same pace:
    small answers (a stroke or two) and phrase-end turns (a few more, late in the bar)."""
    mb = _nc(main)
    beat, half = steps // 4, steps // 2
    head = (0, "dum") in mb
    dm = density([h for h in main["hits"] if h[1] != "clap"])
    groups: dict[frozenset, list[int]] = {}
    n_valid = 0
    for i, p in enumerate(pats):
        if not valid[i]:
            continue
        b = _nc(p)
        if len(b) < 2:
            continue
        n_valid += 1
        if b != mb:
            groups.setdefault(b, []).append(i)
    answers, turns = [], []
    for b, members in sorted(groups.items(), key=lambda kv: (-len(kv[1]), sorted(kv[0]))):
        if head and (0, "dum") not in b:
            continue  # the bar still starts on the dum: the pulse never moves
        added, removed = b - mb, mb - b
        added_steps = {s for s, _ in added}
        if any(s % beat == 0 and s not in added_steps for s, _ in removed):
            continue  # a stroke on the beat is never dropped
        recolour = added_steps & {s for s, _ in removed}
        size = len(added) + len(removed) - len(recolour)
        hits = _median_hits(pats, members)
        if len(hits) < 2 or not dm:
            continue
        ratio = density(hits) / dm  # same pace: about as many strokes as the main groove
        late = sum(1 for s, _ in added | removed if s >= half) / max(1, len(added | removed))
        cand = {"steps": steps, "hits": hits, "count": len(members), "size": size}
        if 1 <= size <= 2 and 0.7 <= ratio <= 1.3 and len(members) >= max(3, 0.02 * n_valid):
            answers.append(cand)
        elif 2 <= size <= 5 and 0.9 <= ratio <= 1.6 and late >= 0.6 and len(members) >= 2:
            turns.append(cand)  # the end of a phrase is never emptier than the groove
    return {"answer": answers[:2], "turn": turns[:2]}


def derived_variations(main: dict) -> dict:
    """Answers (a soft pickup into the next bar) and turns (the last beats filled in, growing),
    built on the groove itself for rhythms that have no recording of their own."""
    steps = main["steps"]
    base = sorted([list(h) for h in main["hits"] if h[1] != "clap"])

    def add(extra):
        have = {h[0] for h in base}
        new = [[st, "tak", v, 0.0] for st, v in extra if st not in have]
        return {"steps": steps, "hits": sorted(base + new)} if new else None

    if steps == 16:
        answers = [add([(15, 0.5)]) or add([(13, 0.45)]), add([(14, 0.42), (15, 0.55)])]
        turns = [add([(10, 0.42), (13, 0.5), (14, 0.6), (15, 0.7)]), add([(9, 0.4), (11, 0.45), (13, 0.55), (15, 0.7)])]
    else:  # 12 steps (triplet feel)
        answers = [add([(11, 0.5)]) or add([(10, 0.45)]), add([(10, 0.42), (11, 0.55)])]
        turns = [add([(7, 0.42), (8, 0.5), (10, 0.6), (11, 0.7)]), add([(8, 0.45), (9, 0.5), (10, 0.6), (11, 0.7)])]

    def uniq(lst):
        out, seen = [], set()
        for p in lst:
            if p and _nc(p, 0.0) not in seen and _nc(p, 0.0) != _nc(main, 0.0):
                seen.add(_nc(p, 0.0))
                out.append(p)
        return out
    return {"answer": uniq(answers), "turn": uniq(turns)}


def level_variant(var: dict, main: dict, base: dict, level: int) -> dict:
    """The same variation carried over to the calm (1) or energetic (3) version of the groove:
    what the player added or changed in the bar, on top of that version (calm stays calm)."""
    if level == 2 or base is main:
        return var
    steps = var["steps"]
    mk = {(h[0], h[1]) for h in main["hits"] if h[1] != "clap"}
    vk = {(h[0], h[1]) for h in var["hits"] if h[1] != "clap"}
    removed = mk - vk
    hits = [list(h) for h in base["hits"] if h[1] != "clap" and ((h[0], h[1]) not in removed or h[0] == 0)]
    eighth = max(1, steps // 8) if steps == 16 else 1
    for s, c, v, o in var["hits"]:
        if c == "clap" or (s, c) in mk or any(h[0] == s for h in hits):
            continue
        if level == 1:
            if s % eighth:
                continue  # calm: only on the eighths, and softer
            v = round(v * 0.75, 3)
        hits.append([s, c, v, o])
    return {"steps": steps, "hits": sorted(hits)}


# ----------------------------------------------------------------------------- built-in rhythms

def _pat(steps: int, spec: str, vel: dict | None = None) -> dict:
    """spec like 'D.T..TD.T...' with D=dum, T=tak, k=ghost tak, C=clap, X=dum+clap."""
    vel = vel or {"D": 1.0, "T": 0.85, "k": 0.35, "C": 0.9}
    hits = []
    for s, ch in enumerate(spec[:steps]):
        if ch == "D":
            hits.append([s, "dum", vel["D"], 0.0])
        elif ch == "T":
            hits.append([s, "tak", vel["T"], 0.0])
        elif ch == "k":
            hits.append([s, "tak", vel["k"], 0.0])
        elif ch == "C":
            hits.append([s, "clap", vel["C"], 0.0])
        elif ch == "X":
            hits.append([s, "dum", vel["D"], 0.0])
            hits.append([s, "clap", vel["C"], 0.0])
    return {"steps": steps, "hits": hits}


BUILTIN_RHYTHMS = [
    # id, Arabic name, description, steps, pattern (one 4/4 bar)
    ("maqsum", "مقسوم", "أشهر إيقاع عربي، مناسب لأغلب الأغاني", 16, "D.T...T.D...T..."),
    ("baladi", "بلدي", "ثقيل وراقص، دمّين في أوله", 16, "D.D...T.D...T..."),
    ("saidi", "صعيدي", "قوي ومرح، الدم يتكرر في النص", 16, "D.T...D.D...T..."),
    ("malfuf", "ملفوف", "سريع وخفيف، مثالي للزفات والدخلات", 16, "D..T..T.D..T..T."),
    ("ayoub", "أيوب", "متسارع ومتكرر، يعطي حماس", 16, "D..TD.T.D..TD.T."),
    ("wahda", "وحدة", "هادي وبسيط للأغاني الرومانسية", 16, "D.......T...T..."),
    ("khaleeji", "خليجي", "تقسيم 3-3-2 بدمّين، إحساس خليجي", 16, "D..D..T.D..D..T."),
    ("sixeight", "سداسي", "ثلاثي راقص للأغاني الخفيفة", 12, "D..T.kD.kT.k"),
]

FILLS = {
    16: [
        _pat(16, "D.T.T.T.TkTkTTTT", {"D": 1.0, "T": 0.8, "k": 0.5, "C": 0.9}),
        _pat(16, "D...D.T.TTTTTTTT", {"D": 1.0, "T": 0.75, "k": 0.5, "C": 0.9}),
        _pat(16, "D.T.D.T.D.TTD.TT", {"D": 1.0, "T": 0.85, "k": 0.5, "C": 0.9}),
    ],
    12: [
        _pat(12, "D..T..TkTTTT", {"D": 1.0, "T": 0.8, "k": 0.5, "C": 0.9}),
        _pat(12, "D.kT.kTTTTTT", {"D": 1.0, "T": 0.8, "k": 0.45, "C": 0.9}),
    ],
}

CLAP_LAYERS = {
    # level -> steps with claps (16-step grid); 12-step uses the beat positions
    16: {1: [4, 12], 2: [4, 12], 3: [0, 4, 8, 10, 12]},
    12: {1: [3, 9], 2: [3, 9], 3: [0, 3, 6, 9]},
}


def clap_layer(steps: int, level: int) -> list:
    lv = max(1, min(3, level))
    pos = CLAP_LAYERS[steps][lv]
    v = {1: 0.55, 2: 0.8, 3: 0.9}[lv]
    return [[s, "clap", v if s % (steps // 4) == 0 else v * 0.8, 0.0] for s in pos]


ENDING = {"steps": 16, "hits": [[0, "dum", 1.0, 0.0], [0, "tak", 0.9, 0.0], [0, "clap", 1.0, 0.0]]}


def builtin_families() -> list[dict]:
    fams = []
    for rid, name, desc, steps, spec in BUILTIN_RHYTHMS:
        main = _pat(steps, spec)
        main.update(id=f"b_{rid}", name=name)
        fams.append({
            "id": f"b_{rid}", "name": f"{name}", "desc": desc, "builtin": True, "feel": "triplet" if steps == 12 else "straight",
            "bpm": None, "kit": None, "patterns": {
                "1": [derive_calm(main)], "2": [main], "3": [derive_energetic(main)],
            }, "fills": FILLS[steps],
        })
    return fams
