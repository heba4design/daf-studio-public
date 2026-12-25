"""Loads the daf encyclopedia (library/library.json) plus the built-in rhythms."""
from __future__ import annotations

import json
import threading

from . import config, groove

_LOCK = threading.Lock()
_STATE = {"lib": None, "mtime": None}
CHAR_AR = {"calm": "هادي", "medium": "متوسط", "energetic": "حماسي"}
# never shown on the site: where each rhythm was recorded
PRIVATE_KEYS = ("title", "url", "channel", "source", "song")


def _generic_names(lib: dict) -> None:
    """Rhythms and kits get neutral names by character and tempo («إيقاع حماسي 2», «دف حماسي 2»),
    never the name of the song they were recorded from."""
    order = {"calm": 0, "medium": 1, "energetic": 2}
    fams = sorted((f for f in lib.get("families", []) if not f.get("builtin")),
                  key=lambda f: (order.get(f.get("character"), 1), f.get("bpm") or 0, f["id"]))
    count: dict[str, int] = {}
    kit_names: dict[str, str] = {}
    for f in fams:
        c = f.get("character") if f.get("character") in CHAR_AR else "medium"
        count[c] = count.get(c, 0) + 1
        f["name"] = f"إيقاع {CHAR_AR[c]} {count[c]}"
        if f.get("kit"):
            kit_names.setdefault(f["kit"], f"دف {CHAR_AR[c]} {count[c]}")
    n = 0
    for k in lib.get("kits", []):
        n += 1
        k["name"] = kit_names.get(k["id"]) or f"طقم دف {n}"


def _clap_names(lib: dict) -> None:
    """Each clap sound gets a plain name from how it sounds: how many people clap (the attack's
    peaks) and how sharp it is (brightness). Never the name of the recording it came from."""
    sets = lib.get("claps") or []
    for c in sets:
        hands, bright = c.get("hands") or 0, c.get("bright") or 0
        tone = "حاد" if bright >= 2600 else ("ناعم" if bright <= 1900 else "")
        size = "جماعة كبيرة" if hands >= 8 else ("جماعة صغيرة" if hands <= 4.5 else "")
        c["name"] = "تصفيق " + (" · ".join(x for x in (tone, size) if x) or "متوسط")
        c["desc"] = (f"{'كثير من المصفقين' if hands >= 8 else 'مصفقين قليلين' if hands <= 4.5 else 'عدد متوسط من المصفقين'}"
                     f"، {'صوت حاد واضح' if tone == 'حاد' else 'صوت ناعم' if tone == 'ناعم' else 'صوت بين الحاد والناعم'}")
    count: dict[str, int] = {}
    for c in sets:
        count[c["name"]] = count.get(c["name"], 0) + 1
    seen: dict[str, int] = {}
    for c in sets:
        if count[c["name"]] > 1:
            seen[c["name"]] = seen.get(c["name"], 0) + 1
            c["name"] = f"{c['name']} {seen[c['name']]}"


def default_clap(lib: dict) -> str | None:
    """The clap sound used when the daf's own recording has none: the wedding album's claps (what
    the site always used), else the biggest group."""
    sets = lib.get("claps") or []
    if not sets:
        return None
    for c in sets:
        if c.get("source") == "daf02":
            return c["id"]
    return max(sets, key=lambda c: c.get("hands") or 0)["id"]


def clap_set(lib: dict, choice: str | None = None, kit: dict | None = None) -> dict | None:
    """The clap sound for a song: the one chosen, else the claps recorded with the daf kit itself
    (same players, same room), else the default."""
    sets = {c["id"]: c for c in lib.get("claps") or []}
    if choice in sets:
        return sets[choice]
    if kit:
        for c in sets.values():
            if c.get("source") and c.get("source") == kit.get("source"):
                return c
    return sets.get(default_clap(lib) or "")


def public(lib: dict) -> dict:
    """The library as the site sees it: no song titles, links or channels."""
    def clean(d: dict) -> dict:
        return {k: v for k, v in d.items() if k not in PRIVATE_KEYS}
    order = {"calm": 0, "medium": 1, "energetic": 2}
    fams = sorted(lib.get("families", []), key=lambda f: (order.get(f.get("character"), 1), f.get("bpm") or 0, f["id"]))
    rank = {f.get("kit"): i for i, f in enumerate(fams)}
    kits = sorted(lib.get("kits", []), key=lambda k: rank.get(k["id"], len(rank)))
    dc = default_clap(lib)
    claps = sorted(lib.get("claps") or [], key=lambda c: (c["id"] != dc, -(c.get("hands") or 0), c.get("bright") or 0))
    # each daf kit says which clap sound plays with it on «تلقائي» (the recording's own claps, if clean)
    kits = [{**clean(k), "clap": (clap_set(lib, None, k) or {}).get("id")} for k in kits]
    return {"families": [clean(f) for f in fams], "builtin": lib.get("builtin", []), "kits": kits,
            "claps": [clean(c) for c in claps], "default_clap": dc}


def load() -> dict:
    path = config.LIBRARY_DIR / "library.json"
    mtime = path.stat().st_mtime if path.exists() else None
    with _LOCK:
        if _STATE["lib"] is not None and _STATE["mtime"] == mtime:
            return _STATE["lib"]
        lib = {"version": 1, "kits": [], "families": []}
        if path.exists():
            lib = json.loads(path.read_text(encoding="utf-8"))
        # real recorded daf only: anything else (such as an old computer-made kit) never reaches the site,
        # nor a daf that rings like metal (jingles, bells): only a plain daf and claps are used
        excluded = lib.get("excluded") or {}
        lib["kits"] = [k for k in lib.get("kits", []) if k.get("id") != "synth" and k.get("samples")
                       and k.get("source") not in excluded]
        for f in lib.get("families", []):
            if f["id"] in excluded:
                f["kit"] = None
                for lst in (f.get("patterns") or {}).values():
                    for p in lst:
                        p["loop"] = None
        lib["claps"] = [c for c in lib.get("claps") or [] if c.get("samples") and c.get("source") not in excluded]
        lib["builtin"] = groove.builtin_families()
        _generic_names(lib)
        _clap_names(lib)
        _STATE.update(lib=lib, mtime=mtime)
        return lib


def default_kit(lib: dict) -> str | None:
    """The real daf kit used when a rhythm has no kit of its own."""
    real = [k for k in lib.get("kits", []) if k.get("samples")]
    if not real:
        return None

    def score(k):
        s = k["samples"]
        n = min(len(s.get("dum", [])), 4) + min(len(s.get("tak", [])), 4) + min(len(s.get("clap", [])), 2)
        return (n, k.get("source") == "daf02")  # a clean daf-only recording first
    return max(real, key=score)["id"]


def clap_kit(lib: dict) -> str | None:
    """Real kit with the most clap samples (lends claps to kits that have none)."""
    real = [k for k in lib.get("kits", []) if k.get("samples", {}).get("clap")]
    return max(real, key=lambda k: len(k["samples"]["clap"]))["id"] if real else None


def kit_meta(lib: dict, kit_id: str) -> dict | None:
    for k in lib.get("kits", []):
        if k["id"] == kit_id:
            return k
    return None


def family(lib: dict, fid: str) -> dict | None:
    for f in lib.get("families", []) + lib.get("builtin", []):
        if f["id"] == fid:
            return f
    return None
