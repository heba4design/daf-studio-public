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


def public(lib: dict) -> dict:
    """The library as the site sees it: no song titles, links or channels."""
    def clean(d: dict) -> dict:
        return {k: v for k, v in d.items() if k not in PRIVATE_KEYS}
    order = {"calm": 0, "medium": 1, "energetic": 2}
    fams = sorted(lib.get("families", []), key=lambda f: (order.get(f.get("character"), 1), f.get("bpm") or 0, f["id"]))
    rank = {f.get("kit"): i for i, f in enumerate(fams)}
    kits = sorted(lib.get("kits", []), key=lambda k: rank.get(k["id"], len(rank)))
    return {"families": [clean(f) for f in fams], "builtin": lib.get("builtin", []), "kits": [clean(k) for k in kits]}


def load() -> dict:
    path = config.LIBRARY_DIR / "library.json"
    mtime = path.stat().st_mtime if path.exists() else None
    with _LOCK:
        if _STATE["lib"] is not None and _STATE["mtime"] == mtime:
            return _STATE["lib"]
        lib = {"version": 1, "kits": [], "families": []}
        if path.exists():
            lib = json.loads(path.read_text(encoding="utf-8"))
        # real recorded daf only: anything else (such as an old computer-made kit) never reaches the site
        lib["kits"] = [k for k in lib.get("kits", []) if k.get("id") != "synth" and k.get("samples")]
        lib["builtin"] = groove.builtin_families()
        _generic_names(lib)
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
