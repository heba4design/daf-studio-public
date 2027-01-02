"""The smart arranger: decides, bar by bar, what the daf plays.

Inputs: the song analysis + user settings + the rhythm library.
Output: a *plan* = list of kept bars with daf level, claps, pattern, fills,
        plus a list of sections the UI can show and override.

Levels: 0 = no daf, 1 = calm (هادي), 2 = medium (متوسط), 3 = energetic (حماسي).
"""
from __future__ import annotations

import math

import numpy as np

from . import groove
from . import words as wordcut

LEVEL_NAMES = {0: "بدون دف", 1: "هادي", 2: "متوسط", 3: "حماسي"}
KIND_NAMES = {"intro": "مقدمة", "verse": "مقطع", "chorus": "قفلة/كورس", "gap": "سكتة", "outro": "خاتمة", "free": "موّال حر",
              "quiet": "هدوء — الأصلية بدون إيقاع"}
# a sung section of a song where the voices change, named by who sings in it
VOICE_NAMES = {0: "المنشد", 1: "المنشد مع الفرقة", 2: "الفرقة"}
# daf / claps loudness against the vocals (LU), by the song's character: a calm song gets a softer daf
BALANCE = {"calm": {"daf": -5.5, "claps": -10.0}, "medium": {"daf": -3.5, "claps": -8.5},
           "energetic": {"daf": -2.5, "claps": -7.5}}
# a sad song: the daf stays well under the voice
BALANCE_SAD = {"daf": -8.0, "claps": -12.0}
MOODS = ("auto", "sad", "happy")

DEFAULTS = {
    "mood": "auto",       # auto | sad (a calmer, lighter, steady daf: no claps, no rolls) | happy (livelier)
    "meter": "auto",      # auto | 4 (a 4/4 song) | 68 (a 6/8 song): read by the analysis
    "style": "auto",      # auto | calm | medium | energetic
    "claps": "auto",      # auto | on | off
    "silence": "auto",    # auto | fill | trim
    "family": "auto",     # auto | <family id> | b_<builtin>
    "kit": "auto",        # auto | <kit id> (real recorded daf only)
    "clap_sound": "auto", # auto (the claps recorded with the daf, else the default) | <clap sound id>
    "intro": "auto",      # auto | none (the song starts at once) | daf (a short daf intro first)
    "intro_bars": 2,      # length of the daf intro, in bars (1, 2 or 4)
    "follow": "auto",     # auto = the daf plays where the original's rhythm plays | off = daf all song long
    "mawwal": "silent",   # the song opens with a mawwal: silent = no daf under it | daf = a calm daf with it
    "edges": "trim",      # a clip's talking / effects / silence before and after the song: trim | keep
    "max_gap_seconds": 8.0,
    "beat_shift": 0,      # manual correction of the bar start, in beats (-2..2)
    "variation": "soul",  # soul = one groove phrased like a real player (answers, turns) | steady = the same bar all song
    "overrides": {},      # section id -> {"level": int, "claps": bool, "gap": "fill"|"trim"}
    "marks": [],          # the user's own marks, in source seconds: [{"t0", "t1", "kind": "cut"|"keep"|"silent"}]
    "words": [],          # words the user took out, in source seconds: [{"t0", "t1", "mode": "beat"|"exact", "fade", "soft"}]
    "mutes": [],          # a voice silenced, in source seconds: [{"t0", "t1", "voice": "lead"|"back"|"all", "fade"}]
}


def merged_settings(s: dict | None) -> dict:
    out = dict(DEFAULTS)
    out.update({k: v for k, v in (s or {}).items() if v is not None})
    return out


# ----------------------------------------------------------------------------- the user's marks
# cut = take this part out · keep = bring back a part the site cut · silent = the daf rests here.
# cut and keep share one layer (a part is either cut or kept); silent is a layer of its own.
MARK_LAYER = {"cut": "cut", "keep": "cut", "silent": "daf"}


def clean_marks(marks, duration: float) -> list[dict]:
    """The user's marks, checked and tidied: inside the song, at least 50 ms long, sorted. Where two
    marks of the same layer overlap, the later one wins (like painting over); touching marks of the
    same kind become one."""
    out: list[dict] = []
    for m in (marks if isinstance(marks, list) else [])[:300]:
        try:
            a, b, kind = float(m["t0"]), float(m["t1"]), str(m["kind"])
        except (KeyError, TypeError, ValueError):
            continue
        if kind not in MARK_LAYER or not (math.isfinite(a) and math.isfinite(b)):
            continue
        a, b = max(0.0, min(a, b)), min(float(duration), max(a, b))
        if b - a < 0.05:
            continue
        layer = MARK_LAYER[kind]
        rest: list[dict] = []
        for o in out:
            if MARK_LAYER[o["kind"]] != layer or o["t1"] <= a or o["t0"] >= b:
                rest.append(o)
                continue
            if o["t0"] < a:
                rest.append({**o, "t1": a})
            if o["t1"] > b:
                rest.append({**o, "t0": b})
        rest.append({"t0": a, "t1": b, "kind": kind})
        out = rest
    out.sort(key=lambda m: (MARK_LAYER[m["kind"]], m["t0"]))
    merged: list[dict] = []
    for m in out:
        if merged and merged[-1]["kind"] == m["kind"] and m["t0"] <= merged[-1]["t1"] + 1e-3:
            merged[-1]["t1"] = max(merged[-1]["t1"], m["t1"])
        else:
            merged.append(dict(m))
    return [{"t0": round(m["t0"], 3), "t1": round(m["t1"], 3), "kind": m["kind"]}
            for m in merged if m["t1"] - m["t0"] >= 0.05]


def mark_on(marks: list[dict], kinds: tuple, a: float, b: float) -> str | None:
    """The mark kind (one of ``kinds``) that covers at least half of [a, b], or None."""
    cover: dict[str, float] = {}
    for m in marks:
        if m["kind"] in kinds:
            o = min(b, m["t1"]) - max(a, m["t0"])
            if o > 0:
                cover[m["kind"]] = cover.get(m["kind"], 0.0) + o
    if not cover:
        return None
    kind = max(cover, key=cover.get)
    return kind if cover[kind] >= 0.5 * (b - a) else None


# ----------------------------------------------------------------------------- sections
def voices_split(an: dict) -> int | None:
    """The song's clear change of voices (see analysis.voices_split), or None."""
    v = an.get("voices") or {}
    return v.get("split") if isinstance(v.get("split"), int) else None


def two_voices(an: dict) -> bool:
    """The song has a second voice (a group behind the lead singer, or answering him) clear enough
    to get a volume of its own in the mixer. One singer all along = one voice."""
    c = (an.get("voices") or {}).get("counts") or {}
    alone, behind, group = (int(c.get(k, 0) or 0) for k in ("0", "1", "2"))
    sung = alone + behind + group
    return sung > 0 and behind + group >= max(4, round(0.08 * sung))


def strong_voices(an: dict) -> list[bool | None]:
    """Per bar: True = the group sings with the lead / answers him (the stronger daf), False = the
    lead alone (the lighter daf), None = nobody sings or the song has no clear change of voices.
    A sung bar with too little singing to judge follows the bar before it."""
    split = voices_split(an)
    out: list[bool | None] = []
    for b in an["bars"]:
        w = b.get("who", -1)
        if split is None or not b["vocal"]:
            out.append(None)
        elif w is None or w < 0:
            out.append(out[-1] if out else None)
        else:
            out.append(w > split)
    return out


def snap_to_breaks(sections: list[dict], bars: list[dict], reach: int) -> None:
    """A change between two sung sections moves to the nearest bar line where the singing clearly
    breaks (a breath or a pause), at most ``reach`` bars away: the daf never changes in the middle
    of a sung line. The original's own percussion changes (light / none) stay where they are."""
    for k in range(1, len(sections)):
        a, b = sections[k - 1], sections[k]
        if a["gap"] or b["gap"] or a["kind"] != "verse" or b["kind"] != "verse" or a.get("light") != b.get("light"):
            continue
        cut = b["start"]
        here = float(bars[cut].get("brk", 0.0))
        if here >= 12.0:
            continue
        lo, hi = max(a["start"] + 2, cut - reach), min(b["end"] - 2, cut + reach)
        if lo > hi:
            continue
        best = max(range(lo, hi + 1), key=lambda c: float(bars[c].get("brk", 0.0)) - 1.5 * abs(c - cut))
        if best != cut and float(bars[best].get("brk", 0.0)) >= here + 4.0:
            a["end"] = b["start"] = best
            b["id"] = f"s{best}"


def build_sections(an: dict) -> list[dict]:
    """Split the song into sections: vocal runs and gaps. A song where the voices clearly change
    (the lead alone / his group with him) is split by who sings; otherwise by its structure label.
    Changes between sung sections sit where a sung line ends."""
    bars = an["bars"]
    strong = strong_voices(an)
    by_voice = voices_split(an) is not None
    gap_of = {}
    for g in an["gaps"]:
        for i in range(g["start_bar"], g["end_bar"]):
            gap_of[i] = g

    def key(i):
        b = bars[i]
        part = strong[i] if by_voice else b["label"]
        return (part, b["free"], b.get("noperc", False), b.get("perc_state", 2) == 1)

    sections = []
    i, B = 0, len(bars)
    while i < B:
        if i in gap_of:
            g = gap_of[i]
            kind = {"intro": "intro", "mid": "gap", "outro": "outro"}[g["kind"]]
            sections.append({"id": f"s{i}", "start": i, "end": g["end_bar"], "kind": kind, "gap": True})
            i = g["end_bar"]
            continue
        j = i + 1
        while j < B and j not in gap_of and key(j) == key(i):
            j += 1
        kind = "free" if bars[i]["free"] else ("quiet" if bars[i].get("noperc") else "verse")
        sections.append({"id": f"s{i}", "start": i, "end": j, "kind": kind, "gap": False, "label": bars[i]["label"],
                         "light": bars[i].get("perc_state", 2) == 1, "strong": strong[i] if by_voice else None})
        i = j
    snap_to_breaks(sections, bars, 1 if by_voice else 2)
    for s in sections:  # who sings most in each sung section (its name in the UI)
        ws = [bars[i].get("who", -1) for i in range(s["start"], s["end"])]
        ws = [w for w in ws if w is not None and w >= 0]
        s["voice"] = max(set(ws), key=ws.count) if (by_voice and ws and not s["gap"]) else None
    return sections


def base_levels(an: dict, sections: list[dict]) -> dict:
    """Energy of each structure label decides calm / medium / energetic (chorus)."""
    bars = an["bars"]
    lab_e: dict[int, list[float]] = {}
    lab_runs: dict[int, int] = {}
    for s in sections:
        if s["gap"] or s["kind"] in ("free", "quiet"):
            continue
        e = [bars[i]["energy"] for i in range(s["start"], s["end"])]
        lab_e.setdefault(s["label"], []).extend(e)
        lab_runs[s["label"]] = lab_runs.get(s["label"], 0) + 1
    mean_e = {k: float(np.mean(v)) for k, v in lab_e.items()}
    levels = {k: 2 for k in mean_e}
    total = sum(len(v) for v in lab_e.values()) or 1
    # a "chorus" that covers most of a calm or medium song is just the song: the daf stays at its
    # main level (an energetic song keeps its strong daf, as before)
    energetic = an.get("character") == "energetic"
    can_lift = {k: energetic or len(v) / total <= 0.5 for k, v in lab_e.items()}
    if len(mean_e) >= 2:
        vals = np.array(list(mean_e.values()))
        med = float(np.median(vals))
        top = max(mean_e, key=mean_e.get)
        bottom = min(mean_e, key=mean_e.get)
        if can_lift[top] and (mean_e[top] - med > 0.06 or (lab_runs.get(top, 0) >= 2 and mean_e[top] > med)):
            levels[top] = 3
        if med - mean_e[bottom] > 0.1:
            levels[bottom] = 1
        # any other label clearly above the median is also chorus-like
        for k, e in mean_e.items():
            if k not in (top, bottom) and e - med > 0.15 and can_lift[k]:
                levels[k] = 3
    return levels


def apply_style(level: int, style: str, character: str) -> int:
    """Kept for compatibility: map a raw label level to the song's two levels."""
    if level == 0:
        return 0
    verse, chorus = song_levels(style, character)
    return chorus if level >= 3 else verse


def song_levels(style: str, character: str) -> tuple[int, int]:
    """Two levels only (verse, chorus): the daf stays balanced and changes only between them."""
    if style == "calm":
        return 1, 1
    if style == "medium":
        return 2, 2
    if style == "energetic":
        return 3, 3
    return {"calm": (1, 2), "medium": (2, 3), "energetic": (2, 3)}.get(character, (2, 3))


def groove_match(pattern: dict, profile: dict | None) -> float | None:
    """-1..1: how well a daf pattern follows the original song's own percussion
    (dums on the kick / bass attacks, taks and claps on the snare / clap attacks)."""
    if not profile or pattern.get("steps") != profile.get("steps"):
        return None
    steps = profile["steps"]
    pl, ph = np.zeros(steps), np.zeros(steps)
    for s, c, v, _ in pattern["hits"]:
        (pl if c == "dum" else ph)[int(s) % steps] += float(v)

    def corr(a, b):
        a, b = a - a.mean(), b - b.mean()
        den = float(np.sqrt((a * a).sum() * (b * b).sum()))
        return float((a * b).sum() / den) if den > 1e-9 else 0.0

    lo, hi = np.array(profile["low"]), np.array(profile["high"])
    # the bar start may sit on another beat of the song: compare on every beat rotation
    return max(0.5 * (corr(pl, np.roll(lo, -r)) + corr(ph, np.roll(hi, -r))) for r in range(0, steps, steps // 4))


# ----------------------------------------------------------------------------- family choice
def rank_families(an: dict, lib: dict, character: str | None = None, mood: str = "auto") -> list[dict]:
    """Every rhythm that can go with the song, the best first: [{"fam", "score", "tempo" (octaves
    away), "same_feel", "same_character", "groove" (-1..1 or None)}]. The same scores that pick the
    rhythm by itself («تلقائي»), kept so the next best ones can be suggested."""
    character = character or an["character"]
    feel = an["feel"]
    bpm = an["bpm"]
    order = {"calm": 0, "medium": 1, "energetic": 2}
    out: list[dict] = []
    for f in lib.get("families", []):
        if not f["patterns"].get("2"):
            continue
        if feel == "triplet" and f.get("feel") != "triplet":
            continue  # a song in 6/8 gets a daf in 6/8: a 4/4 groove never fits it
        fb = f.get("bpm") or bpm
        # tempo distance in octaves, half/double time allowed with a small penalty
        d = min(abs(math.log2(bpm / fb)), abs(math.log2(bpm / (fb * 2))) + 0.15, abs(math.log2(bpm / (fb / 2))) + 0.15)
        score = -d * 3.0
        score += 0.6 if f.get("feel") == feel else -1.5
        # a calm song gets a calm rhythm: the character matters as much as a close tempo
        score -= (1.0 if mood == "sad" else 0.5) * abs(order.get(f.get("character"), 1) - order.get(character, 1))
        # a steady, clear groove: dum on the first step, and a main pattern the song really repeats
        main = f["patterns"]["2"][0]
        score += 0.3 if any(h[0] == 0 and h[1] == "dum" for h in main["hits"]) else -0.8
        if mood == "sad":
            # a sad song: a light groove with room between the strokes
            per_beat = sum(1 for h in main["hits"] if h[1] != "clap" and h[2] >= 0.3) / 4.0
            score -= 0.4 * max(0.0, per_beat - 1.5)
        bars_total = max(1.0, (f.get("duration") or 180.0) * (f.get("bpm") or bpm) / 240.0)
        score += 0.5 * min(1.0, main.get("count", 0) / bars_total * 2.0)
        # follow the original song's own rhythm when its music had a clear beat
        prof = an.get("groove")
        m = None
        if prof and prof.get("clarity", 0) > 0.2 and abs(math.log2(bpm / fb)) < 0.35:
            m = groove_match(main, prof)
            if m is not None:
                score += 1.5 * m * min(1.0, prof["clarity"] / 0.45)
        out.append({"fam": f, "score": score, "tempo": d, "same_feel": f.get("feel") == feel,
                    "same_character": f.get("character", "medium") == character, "groove": m})
    # the basic Arabic rhythms compete only when the song's own rhythm clearly points to one
    prof = an.get("groove")
    if prof and prof.get("clarity", 0) > 0.2:
        for f in lib.get("builtin", []):
            if f.get("feel") != feel:
                continue
            m = groove_match(f["patterns"]["2"][0], prof)
            if m is None:
                continue
            score = 0.6 - 0.3 + 0.3 - 0.35 + 1.5 * m * min(1.0, prof["clarity"] / 0.45)
            out.append({"fam": f, "score": score, "tempo": 0.0, "same_feel": True, "same_character": None, "groove": m})
    out.sort(key=lambda r: -r["score"])  # stable: on a tie the first one stays first, as before
    return out


def choose_family(an: dict, lib: dict, settings: dict, character: str | None = None, mood: str = "auto") -> dict:
    fams = lib.get("families", []) + lib.get("builtin", [])
    want = settings.get("family", "auto")
    if want != "auto":
        for f in fams:
            if f["id"] == want:
                return f
    ranked = rank_families(an, lib, character, mood)
    if ranked:
        return ranked[0]["fam"]
    # no library yet -> a built-in rhythm that matches the feel
    feel, bpm = an["feel"], an["bpm"]
    name = "b_sixeight" if feel == "triplet" else ("b_malfuf" if bpm >= 120 else "b_maqsum")
    return next((f for f in lib.get("builtin", []) if f["id"] == name), lib.get("builtin", [{}])[0])


def song_feel(an: dict, st: dict) -> tuple[str, str]:
    """The song's character and mood as the arrangement uses them (a sad song counts as calm)."""
    mood = st.get("mood") if st.get("mood") in MOODS else "auto"
    character = an["character"]
    if mood == "sad":
        character = "calm"
    elif mood == "happy" and character == "calm":
        character = "medium"
    return character, mood


def suggest_daf(an: dict, lib: dict, st: dict, current: str, tried: list[str]) -> dict | None:
    """Another daf that suits the song, chosen (not at random): the best rhythm after the current one
    and those already tried, with its own real daf sound, and why it suits the song (codes)."""
    character, mood = song_feel(an, st)
    ranked = rank_families(an, lib, character, mood)
    skip = set(tried) | {current}
    cands = [r for r in ranked if r["fam"]["id"] not in skip]
    if not cands:
        return None
    r = cands[0]
    f = r["fam"]
    cur = next((x["fam"] for x in ranked if x["fam"]["id"] == current), None) or next(
        (x for x in lib.get("families", []) + lib.get("builtin", []) if x["id"] == current), None)

    def strokes(fam: dict | None) -> int:
        try:
            return sum(1 for h in fam["patterns"]["2"][0]["hits"] if h[1] != "clap" and h[2] >= 0.3)
        except (TypeError, KeyError, IndexError):
            return 0

    why = []
    if r["groove"] is not None and r["groove"] > 0.3:
        why.append("groove")
    if r["tempo"] < 0.12:
        why.append("tempo")
    if r["same_character"]:
        why.append("character:" + character)
    main = f["patterns"]["2"][0]
    if any(h[0] == 0 and h[1] == "dum" for h in main["hits"]):
        why.append("steady")
    a, b = strokes(f), strokes(cur)
    if cur is not None and a and b:
        if a < b - 1:
            why.append("simpler")
        elif a > b + 1:
            why.append("richer")
    from . import library as _library
    kit = f.get("kit") if _library.kit_meta(lib, f.get("kit") or "") else None
    return {"family": f["id"], "family_name": f.get("name", ""), "kit": kit, "why": why,
            "rank": len(ranked) - len(cands) + 1, "total": len(ranked)}


def groove_set(fam: dict) -> dict:
    """The song's single groove at three intensities, with its own roll and clap figure."""
    pats = fam["patterns"]
    main = (pats.get("2") or pats.get("1") or pats.get("3"))[0]
    if fam.get("coherent") or fam.get("builtin"):
        lv = {k: (pats.get(k) or [None])[0] for k in ("1", "2", "3")}
        lv["1"] = lv["1"] or groove.derive_calm(main)
        lv["3"] = lv["3"] or groove.derive_energetic(main)
    else:  # older library: keep only versions that share the main skeleton
        lv = groove.coherent_levels(main, pats.get("1", []) + pats.get("2", [])[1:] + pats.get("3", []))
    lv["2"] = main
    gs = {1: lv["1"], 2: lv["2"], 3: lv["3"], "fill": groove.fill_from(main),
          "claps": groove.clap_figure(main), "steps": main["steps"]}
    # the daf's soul: answers and turns from the rhythm's own recording, else built on the groove,
    # each carried over to the calm and energetic versions
    real = fam.get("variations") or {}
    made = groove.derived_variations(main)
    for kind in ("answer", "turn"):
        pats = [p for p in real.get(kind, []) if p.get("steps") == main["steps"]] or made[kind]
        gs[kind] = {k: [groove.level_variant(p, main, gs[k], k) for p in pats] for k in (1, 2, 3)}
    for a, b in (("turn", "answer"), ("answer", "turn")):
        if not gs[a][2]:  # a groove with no room left (every step played): the other kind stands in
            gs[a] = {k: list(reversed(v)) for k, v in gs[b].items()}
    return gs


def family_pattern(fam: dict, level: int, variant: int = 0, steps_hint: int = 16) -> dict:
    return groove_set(fam)[max(1, min(3, level))]


# ----------------------------------------------------------------------------- the plan
def apply_intro(st: dict, an: dict, sections: list[dict], plan_bars: list[dict], follow: bool, verse_lv: int,
                character: str, overrides: dict) -> tuple[int, int]:
    """What comes before the singing: nothing (the song starts at once) or a short daf intro.

    auto: a daf intro when the original has rhythm there (or, without that analysis, when the
    singing starts with the daf); none when the song opens with a mawwal. Returns
    (daf bars to add in front of the song, level of the intro daf)."""
    bars = an["bars"]
    dur = an["duration"]
    mode = st.get("intro") if st.get("intro") in ("auto", "none", "daf") else "auto"
    try:
        n_req = max(1, min(8, int(st.get("intro_bars") or 2)))
    except (TypeError, ValueError):
        n_req = 2
    sung = [x for x in sections if not x["gap"]]
    first_lv = sung[0].get("level", 0) if sung else 0
    daf_lv = next((x["level"] for x in sung if x.get("level", 0) > 0), verse_lv) or verse_lv
    sec = sections[0] if sections and sections[0]["gap"] and sections[0]["kind"] == "intro" else None
    idx = [i for i in range(sec["start"], sec["end"]) if bars[i]["t0"] < dur - 0.05 and not bars[i].get("edge")] if sec else []
    n = len(idx)
    ov = overrides.get(sec["id"], {}) if sec else {}
    if mode == "auto":
        if follow and idx:
            wants = float(np.mean([bars[i].get("perc_state", 2) >= 1 for i in idx])) >= 0.5
        else:
            wants = first_lv > 0
        if not wants:
            mode = "none"
    if mode == "none":
        n_keep, add, lv = 0, 0, 0
        if n and bars[idx[-1]]["active"] > 0.02:
            n_keep = 1  # never cut a pickup: someone already sings in the last intro bar
    elif mode == "daf":
        n_keep = min(n, n_req)
        add, lv = n_req - n_keep, daf_lv
    else:
        gap_mode = ov.get("gap") or st["silence"]
        if n:
            n_keep, add = (n if gap_mode == "fill" else (1 if gap_mode == "trim" else min(n, 2))), 0
        else:
            n_keep, add = 0, (1 if first_lv > 0 else 0)
        lv = daf_lv
    if "level" in ov:
        lv = int(ov["level"])
    keep = set(idx[n - n_keep:]) if n_keep else set()
    for i in idx:
        pb = plan_bars[i]
        pb["keep"] = i in keep
        pb["level"] = lv
        if st["claps"] == "on":
            pb["claps"] = lv > 0
        elif st["claps"] == "off" or lv == 0:
            pb["claps"] = False
        else:
            pb["claps"] = lv == 3 or (lv == 2 and character == "energetic")
        if "claps" in ov:
            pb["claps"] = bool(ov["claps"]) and lv > 0
    if sec:
        bar_len = float(np.median([bars[i]["t1"] - bars[i]["t0"] for i in idx])) if idx else 2.0
        sec["trimmed_bars"] = n - len(keep)
        sec["trimmed_seconds"] = round(sec["trimmed_bars"] * bar_len, 2)
        sec["level"] = lv
        sec["claps"] = any(plan_bars[i]["claps"] for i in keep)
    return add, (lv if lv > 0 else daf_lv)


def make_plan(an: dict, lib: dict, settings: dict | None = None) -> dict:
    st = merged_settings(settings)
    bars = an["bars"]
    B = len(bars)
    dur = an["duration"]
    # the mood the user picked: a sad song gets a calm, light, steady daf (no claps, no rolls, the
    # daf comes in softly); a happy one at least a medium daf with claps on the chorus
    character, mood = song_feel(an, st)
    st["mood"] = mood
    style = st["style"]
    if mood == "sad" and style == "auto":
        style = "calm"
    claps_mode = "off" if mood == "sad" and st["claps"] == "auto" else st["claps"]
    sections = build_sections(an)
    lab_levels = base_levels(an, sections)
    overrides = st.get("overrides") or {}
    bar_len = float(np.median([b["t1"] - b["t0"] for b in bars])) if bars else 2.0

    fam = choose_family(an, lib, st, character, mood)
    from . import library as _library

    kit_id = st["kit"] if st["kit"] != "auto" else fam.get("kit")
    if not _library.kit_meta(lib, kit_id or ""):
        # an old or unknown choice (such as the removed computer-made sound) acts like «تلقائي»: real daf only
        kit_id = fam.get("kit") if _library.kit_meta(lib, fam.get("kit") or "") else _library.default_kit(lib)
    cset = _library.clap_set(lib, st.get("clap_sound"), _library.kit_meta(lib, kit_id or ""))

    plan_bars = [{"i": i, "keep": True, "level": 2, "claps": False, "role": "verse", "fill": False,
                  "section": None, "pattern": None, "busy": False} for i in range(B)]

    # bars entirely after the end of the audio are grid padding
    for pb in plan_bars:
        if bars[pb["i"]]["t0"] >= dur - 0.05:
            pb["keep"] = False

    max_keep = max(2, min(8, int(round(st["max_gap_seconds"] / max(bar_len, 0.5) / 2)) * 2))
    verse_lv, chorus_lv = song_levels(style, character)
    # follow the original song: no daf where its percussion stops (needs the percussion analysis)
    follow = st.get("follow") != "off" and bool(an.get("orig_perc"))

    def silent_in_original(idx: list[int]) -> bool:
        return follow and bool(idx) and float(np.mean([bars[i].get("perc_state", 2) == 0 for i in idx])) >= 0.5

    # level of every sung section (verse or chorus); a short section between two sections of
    # the same level follows them, so the daf does not flicker between levels
    voc_secs = [x for x in sections if not x["gap"] and x["kind"] != "free" and not (follow and x["kind"] == "quiet")]
    # a song where the voices clearly change: the lead singer alone gets the lighter daf, his group
    # (singing with him or answering him) the stronger one with claps. Otherwise the song's sections.
    by_voice = voices_split(an) is not None
    if by_voice:
        sec_lv = {x["id"]: chorus_lv if x.get("strong") else verse_lv for x in voc_secs}
        is_chorus = {x["id"]: bool(x.get("strong")) for x in voc_secs}
    else:
        sec_lv = {x["id"]: apply_style(lab_levels.get(x.get("label"), 2), style, character) for x in voc_secs}
        is_chorus = {x["id"]: lab_levels.get(x.get("label"), 2) >= 3 for x in voc_secs}
    for k in range(1, len(voc_secs) - 1):
        x, a, b = voc_secs[k], voc_secs[k - 1], voc_secs[k + 1]
        if x["end"] - x["start"] < (3 if by_voice else 8) and sec_lv[a["id"]] == sec_lv[b["id"]] != sec_lv[x["id"]]:
            sec_lv[x["id"]] = sec_lv[a["id"]]
            is_chorus[x["id"]] = is_chorus[a["id"]]
    bar_lv = {}
    for x in voc_secs:
        for i in range(x["start"], x["end"]):
            bar_lv[i] = sec_lv[x["id"]]

    first_sung = next((x["id"] for x in sections if not x["gap"]), None)
    for s in sections:
        ov = overrides.get(s["id"], {})
        idx = list(range(s["start"], s["end"]))
        for i in idx:
            plan_bars[i]["section"] = s["id"]
        if s["gap"]:
            mode = ov.get("gap") or st["silence"]
            n = len(idx)
            keep_idx = list(idx)
            if s["kind"] == "intro":
                n_keep = n if mode == "fill" else (1 if mode == "trim" else min(n, 2))
                keep_idx = idx[n - n_keep:] if n_keep else []
                role = "intro"
            elif s["kind"] == "outro":
                # after the last word the song ends: the daf closes with its final stroke right there
                # (no bars of daf alone), unless the user asked to keep the silences («عبّي»)
                n_keep = n if mode == "fill" else 0
                keep_idx = idx[:n_keep]
                role = "outro"
            else:
                if mode == "fill":
                    n_keep = n
                elif mode == "auto" and silent_in_original(idx):
                    n_keep = min(n, 1)  # the original rests here too: a short breath, no daf solo
                elif mode == "trim":
                    n_keep = min(n, 1 if bar_len >= 1.6 else 2)
                else:
                    n_keep = n if n <= max_keep else max_keep
                if n_keep < n and (n - n_keep) % 2 == 1 and n_keep + 1 <= n:
                    n_keep += 1  # remove an even number of bars to keep the phrase
                half = n_keep // 2
                keep_idx = idx[:half] + idx[n - (n_keep - half):] if n_keep < n else idx
                role = "solo" if n >= 2 else "verse"
            s["trimmed_bars"] = n - len(keep_idx)
            s["trimmed_seconds"] = round(s["trimmed_bars"] * bar_len, 2)
            s["mode"] = mode
            for i in idx:
                plan_bars[i]["keep"] = plan_bars[i]["keep"] and i in keep_idx
                plan_bars[i]["role"] = role
            # the same groove simply continues through the silence, at the level around it
            def around(rng):
                return next((bar_lv[j] for j in rng if j in bar_lv), None)
            prev_lv = around(range(s["start"] - 1, -1, -1))
            next_lv = around(range(s["end"], B))
            if role == "intro":
                lv = next_lv or verse_lv
            elif role == "outro":
                lv = prev_lv or verse_lv
            else:
                lv = max(prev_lv or verse_lv, next_lv or verse_lv)
            if role != "intro" and silent_in_original(idx) and mode != "fill":
                lv = 0
            s["auto_level"] = lv
            if "level" in ov:
                lv = int(ov["level"])
            s["level"] = lv
            for i in idx:
                plan_bars[i]["level"] = lv
        else:
            if s["kind"] == "free" or (s["kind"] == "quiet" and follow):
                lv = 0  # a mawwal, or the original's rhythm rests here: no daf
                if s["id"] == first_sung and st.get("mawwal") == "daf":
                    lv = 1  # chosen: a calm daf under the opening mawwal
            else:
                if s["kind"] == "quiet":
                    s["kind"] = "verse"  # not following the original: an ordinary sung section
                lv = sec_lv[s["id"]]
                if is_chorus[s["id"]]:
                    s["kind"] = "chorus"
                if follow and s.get("light"):
                    lv = min(lv, 1)  # the original plays only light percussion here
            s["auto_level"] = lv
            if "level" in ov:
                lv = int(ov["level"])
            s["level"] = lv
            s["trimmed_bars"] = 0
            s["trimmed_seconds"] = 0.0
            # very fast lyrics in this section: keep the daf tight (no ghost notes), for the whole section
            busy = bool(idx) and float(np.median([bars[i]["syl"] for i in idx])) > 5.5
            for i in idx:
                plan_bars[i]["level"] = lv
                plan_bars[i]["role"] = s["kind"]
                plan_bars[i]["busy"] = busy

        # claps
        for i in idx:
            pb = plan_bars[i]
            lv = pb["level"]
            if claps_mode == "off" or lv == 0:
                c = False
            elif claps_mode == "on":
                c = True
            else:
                c = lv == 3 or (lv == 2 and character == "energetic")
                if by_voice and s.get("kind") in ("verse", "chorus"):
                    c = lv >= 2 and bool(s.get("strong"))  # the claps come in with the group
            if "claps" in ov:
                c = bool(ov["claps"]) and lv > 0
            pb["claps"] = c
        s["claps"] = any(plan_bars[i]["claps"] for i in idx) if idx else False

    # a sad song starts as it is (no daf in front of it) unless a daf intro was chosen
    intro_st = {**st, "claps": claps_mode,
                "intro": "none" if mood == "sad" and st.get("intro", "auto") == "auto" else st.get("intro")}
    intro_bars, intro_level = apply_intro(intro_st, an, sections, plan_bars, follow, verse_lv, character, overrides)
    # a clip's opening / closing that is not the song (talking, sound effects, a silent picture)
    keep_edges = st.get("edges") == "keep"
    for pb in plan_bars:
        b = bars[pb["i"]]
        if b.get("edge") and b["t0"] < dur - 0.05:
            pb.update(keep=keep_edges, level=0, claps=False, fill=False, role="edge")

    # the user's own marks have the last word. Whole bars only (a bar follows the mark that covers
    # most of it), so the daf keeps its steady rhythm across a cut.
    marks = clean_marks(st.get("marks"), dur)
    st["marks"] = marks
    user = {"cut": 0.0, "keep": 0.0, "silent": 0.0}

    def span(i: int) -> float:
        return max(0.0, min(bars[i]["t1"], dur) - max(bars[i]["t0"], 0.0))

    if marks:
        for pb in plan_bars:
            b = bars[pb["i"]]
            a, z = max(0.0, b["t0"]), min(dur, b["t1"])
            if z - a < 0.05:
                continue  # grid padding after the end of the song
            kind = mark_on(marks, ("cut", "keep"), a, z)
            if kind == "cut" and pb["keep"]:
                pb.update(keep=False, user="cut")
                user["cut"] += z - a
            elif kind == "keep" and not pb["keep"]:
                pb.update(keep=True, user="keep")
                user["keep"] += z - a
            if mark_on(marks, ("silent",), a, z):
                pb.update(level=0, claps=False, fill=False, user_silent=True)
                if pb["keep"]:
                    user["silent"] += z - a
        if not any(pb["keep"] for pb in plan_bars):
            raise ValueError("القص شال الأغنية كلها. خلّ جزء منها على الأقل.")
        for s in sections:
            idx = range(s["start"], s["end"])
            s["user_cut_seconds"] = round(sum(span(i) for i in idx if plan_bars[i].get("user") == "cut"), 2)
            s["user_silent_seconds"] = round(sum(span(i) for i in idx if plan_bars[i].get("user_silent") and plan_bars[i]["keep"]), 2)
            if any(plan_bars[i]["keep"] and plan_bars[i]["claps"] for i in idx) != s.get("claps"):
                s["claps"] = any(plan_bars[i]["keep"] and plan_bars[i]["claps"] for i in idx)
    # removed words change nothing here: their bars are only made shorter when the song is put
    # together, and the daf plays on through them (see renderer.build_timeline)
    words = wordcut.clean(st.get("words"), dur)
    st["words"] = words
    st["mutes"] = wordcut.clean_mutes(st.get("mutes"), dur)
    if words and not any(pb["keep"] and min(bars[pb["i"]]["t1"], dur) > max(bars[pb["i"]]["t0"], 0.0) + 0.05
                   and wordcut.pieces(max(bars[pb["i"]]["t0"], 0.0), min(bars[pb["i"]]["t1"], dur), words)
                   for pb in plan_bars):
        raise ValueError("الكلمات المحذوفة شالت الأغنية كلها. خلّ جزء منها على الأقل.")
    edge_cut = sum(span(pb["i"]) for pb in plan_bars
                   if bars[pb["i"]].get("edge") and not pb["keep"] and pb.get("user") != "cut" and bars[pb["i"]]["t0"] < dur - 0.05)
    for s in sections:  # recount what each silence lost
        if s["gap"]:
            lost = [i for i in range(s["start"], s["end"]) if not plan_bars[i]["keep"] and bars[i]["t0"] < dur - 0.05]
            s["trimmed_bars"] = len(lost)
            s["trimmed_seconds"] = round(sum(min(bars[i]["t1"], dur) - max(bars[i]["t0"], 0.0) for i in lost), 2)
    kept = [pb for pb in plan_bars if pb["keep"]]

    # fills (رولة): only into a louder section, and when the singing starts after the intro
    for k, pb in enumerate(kept):
        if pb["level"] == 0:
            continue
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        if nxt is None:
            continue
        new_section = nxt["section"] != pb["section"]
        vocal_entry = (not bars[pb["i"]]["vocal"]) and bars[nxt["i"]]["vocal"]
        if nxt["level"] == 0:
            continue  # the daf stops after this bar (mawwal / the original rests): no roll into silence
        lift = new_section and nxt["level"] > pb["level"]
        first_entry = pb["role"] == "intro" and vocal_entry
        if (lift or first_entry) and mood != "sad":  # a sad song: no rolls
            pb["fill"] = True

    # ONE groove for the whole song, phrased the way a real player phrases it (soul, the default):
    # the first bars of each phrase keep the groove, the 4th answers with a small variation and the
    # 8th (or a section's last bar) turns into what comes next. Answers and turns take turns, so
    # the same variation never comes twice in a row. steady = the very same bar all song long.
    steps = 12 if an["feel"] == "triplet" else 16
    soul = st.get("variation") != "steady"
    n_ans = n_turn = pos = 0
    for k, pb in enumerate(kept):
        pos = pos + 1 if k and kept[k - 1]["section"] == pb["section"] else 0
        pb["variant"] = 0
        pb["pattern_level"] = pb["level"]
        pb["ppos"] = pos
        if not soul or pb["level"] == 0 or pb["fill"] or pb["role"] == "edge":
            continue
        nxt = kept[k + 1] if k + 1 < len(kept) else None
        section_end = nxt is None or nxt["section"] != pb["section"]
        rested = k == 0 or kept[k - 1].get("variant", 0) == 0
        if pos % 8 == 7 or (section_end and pos >= 3 and rested):
            pb["variant"] = f"t{n_turn % 2}"
            n_turn += 1
        elif pos % 8 == 3 or (section_end and pos >= 1 and rested):
            pb["variant"] = f"a{n_ans % 2}"
            n_ans += 1


    # summary for the UI
    trimmed = sum(s.get("trimmed_seconds", 0.0) for s in sections)
    filled = sum(1 for s in sections if s["gap"] and s.get("level", 0) > 0 and s.get("trimmed_bars", 0) == 0)
    cut = sum(1 for s in sections if s["gap"] and s.get("trimmed_bars", 0) > 0)
    for s in sections:
        s["name"] = KIND_NAMES.get(s["kind"], s["kind"])
        if s.get("voice") is not None and s["kind"] in ("verse", "chorus"):
            s["name"] = VOICE_NAMES.get(s["voice"], s["name"])
        s["level_name"] = LEVEL_NAMES.get(s.get("level", 0), "")
        s["t0"] = round(max(0.0, bars[s["start"]]["t0"]), 3)
        s["t1"] = round(min(dur, bars[s["end"] - 1]["t1"]), 3)

    return {
        "groove_match": groove_match(groove_set(fam)[2], an.get("groove")),
        "settings": st, "family": fam["id"], "family_name": fam.get("name", ""), "kit": kit_id,
        "clap_set": cset["id"] if cset else None, "clap_name": cset.get("name", "") if cset else "",
        "steps": steps, "bars": plan_bars, "sections": sections, "intro_bars": intro_bars, "intro_level": intro_level,
        "follow": follow, "mood": mood,
        "balance": BALANCE.get(st["style"]) if st["style"] in BALANCE else (
            BALANCE_SAD if mood == "sad" else BALANCE.get(character, BALANCE["medium"])),
        "summary": {
            "gaps_filled": filled, "gaps_trimmed": cut, "trimmed_seconds": round(trimmed, 1),
            "edge_trimmed_seconds": round(edge_cut, 1),
            "user_cut_seconds": round(user["cut"], 1), "user_keep_seconds": round(user["keep"], 1),
            "user_silent_seconds": round(user["silent"], 1), "marks": len(marks),
            "words": len(words), "words_seconds": round(wordcut.total(words), 1), "mutes": len(st["mutes"]),
            "bars_kept": len(kept), "bars_total": sum(1 for b in bars if b["t0"] < dur - 0.05),
        },
    }
