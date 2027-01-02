"""End-to-end processing of one song (used by the web jobs and by the CLI test)."""
from __future__ import annotations

import json
import logging
import shutil
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from . import analysis, arranger, audio_io, config, library, renderer, separation
from . import words as wordcut

log = logging.getLogger("daf.pipeline")
ENGINE = 7  # 3 = natural daf + groove match; 4 = follows the original's rhythm; 5 = calm songs, half time, clip edges; 6 = the daf has soul (phrased variations); 7 = the lead singer and his group apart, changes only where a sung line ends


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def prepare(job_dir: Path, src: Path, quality: str = "hq", double_pass: bool = False, progress=None,
            meter: str = "auto") -> dict:
    """Decode, separate and analyse. Results are cached in ``job_dir``."""
    p = progress or (lambda frac, step: None)
    job_dir.mkdir(parents=True, exist_ok=True)
    info = audio_io.probe(src)
    if not info["has_audio"]:
        raise RuntimeError("الملف ما فيه صوت")
    wav = job_dir / "source.wav"
    p(0.01, "decode")
    if not wav.exists():
        audio_io.decode(src, wav)
    mix = audio_io.load(wav)
    meta = {"duration": round(mix.shape[1] / config.SR, 2), "has_video": info["has_video"], "source_file": src.name}

    voc_p, inst_p = job_dir / "vocals_src.flac", job_dir / "instrumental_src.flac"
    if not voc_p.exists():
        p(0.03, "separate")
        t = time.time()
        voc, inst = separation.separate_vocals(mix, quality, progress=lambda f: p(0.03 + 0.44 * f, "separate"))
        if double_pass:
            p(0.47, "clean")
            voc2, rest = separation.separate_vocals(voc, quality)
            meta["second_pass_removed_db"] = round(10 * np.log10((np.mean(rest**2) + 1e-12) / (np.mean(voc**2) + 1e-12)), 1)
            voc, inst = voc2, inst + rest
        meta["separation_seconds"] = round(time.time() - t, 1)
        audio_io.save(voc_p, voc)
        audio_io.save(inst_p, inst)
    else:
        voc, inst = audio_io.load(voc_p), audio_io.load(inst_p)

    # the lead singer apart from the group behind him (who sings decides how strong the daf is, and
    # each voice gets its own volume). Optional: without it the daf follows the song's sections.
    lead_p = job_dir / "lead_src.flac"
    lead = None
    if lead_p.exists():
        lead = audio_io.load(lead_p)
    elif quality != "fast":
        p(0.5, "voices")
        t = time.time()
        try:
            lead = separation.separate_lead(voc, progress=lambda f: p(0.5 + 0.06 * f, "voices"))
            audio_io.save(lead_p, lead)
            meta["voices_seconds"] = round(time.time() - t, 1)
        except Exception as e:  # noqa: BLE001 - optional: everything works without it
            log.warning("lead / group separation failed: %s", e)
            lead = None
    if lead is not None and lead.shape[1] != voc.shape[1]:
        n = voc.shape[1]
        lead = lead[:, :n] if lead.shape[1] >= n else np.pad(lead, ((0, 0), (0, n - lead.shape[1])))

    an_p = job_dir / "analysis.json"
    if not an_p.exists():
        p(0.56, "analyze")
        drums = None
        if float(np.mean(inst ** 2)) >= 0.01 * float(np.mean(voc ** 2) + 1e-12):  # there is music to follow
            dr_p = job_dir / "drums_src.flac"
            try:
                if dr_p.exists():
                    drums = audio_io.load(dr_p)
                else:
                    drums = separation.separate_percussion(inst, progress=lambda f: p(0.56 + 0.04 * f, "analyze"))
                    audio_io.save(dr_p, drums)
            except Exception as e:  # noqa: BLE001 - optional: the analysis works without it
                log.warning("percussion separation failed: %s", e)
                drums = None
        an = analysis.analyze(mix, voc, inst, progress=lambda f: p(0.6 + 0.15 * f, "analyze"), drums=drums, meter=meter,
                              lead=lead)
        # leftover music inside the silences (before gating), relative to the singing
        leak = _leak_db(voc, an)
        an["leak_db"] = leak
        _write_json(an_p, an)
    meta_p = job_dir / "meta.json"
    old = _read_json(meta_p) if meta_p.exists() else {}
    old.update(meta)
    _write_json(meta_p, old)
    return old


def _leak_db(voc: np.ndarray, an: dict) -> float | None:
    sr = config.SR
    m = np.abs(voc).mean(axis=0)
    gap_e, voc_e = [], []
    for b in an["bars"]:
        a, z = int(max(0, b["t0"]) * sr), int(min(an["duration"], b["t1"]) * sr)
        if z <= a:
            continue
        e = float(np.mean(m[a:z] ** 2))
        (voc_e if b["vocal"] else gap_e).append(e)
    if not gap_e or not voc_e:
        return None
    return round(10 * np.log10((np.median(gap_e) + 1e-14) / (np.median(voc_e) + 1e-14)), 1)


def render_job(job_dir: Path, settings: dict | None = None, gains: dict | None = None, progress=None) -> dict:
    """Arrange + render + export. Fast (no separation); used for every re-render."""
    p = progress or (lambda frac, step: None)
    an = _read_json(job_dir / "analysis.json")
    meta = _read_json(job_dir / "meta.json")
    st = arranger.merged_settings(settings)
    if st.get("beat_shift"):
        an = shift_beats(an, int(st["beat_shift"]))
    lib = library.load()
    p(0.78, "arrange")
    plan = arranger.make_plan(an, lib, st)
    st["words"], st["mutes"] = plan["settings"]["words"], plan["settings"]["mutes"]  # as checked
    p(0.84, "render")
    voc_src = audio_io.load(job_dir / "vocals_src.flac")
    lead_src = None
    if (job_dir / "lead_src.flac").exists():  # the lead singer apart from his group: a volume for each
        lead_src = audio_io.load(job_dir / "lead_src.flac")
        n = voc_src.shape[1]
        lead_src = lead_src[:, :n] if lead_src.shape[1] >= n else np.pad(lead_src, ((0, 0), (0, n - lead_src.shape[1])))
    # the parts where the user silenced a voice: the lead singer, his group or the whole voice (the song
    # keeps its time, and the daf plays on)
    voc_src, lead_src = wordcut.apply_mutes(voc_src, lead_src, plan["settings"].get("mutes") or [], config.SR)
    out = renderer.render(an, plan, voc_src, lib, gate=st.get("gate", True) is not False, lead_src=lead_src)
    p(0.93, "export")
    rd = job_dir / "render"
    rd.mkdir(exist_ok=True)
    shutil.rmtree(rd / "trial", ignore_errors=True)  # a daf tried on the earlier version
    names = ("vocals", "daf", "claps") + (("lead", "back") if "lead" in out else ())
    for name in names:
        audio_io.save(rd / f"{name}.flac", out[name])
    if "lead" not in out:
        for name in ("lead", "back"):  # stems of an earlier render
            (rd / f"{name}.flac").unlink(missing_ok=True)
    mix = renderer.master(out["vocals"], out["daf"], out["claps"], gains, lead=out.get("lead"), back=out.get("back"))
    audio_io.save(rd / "mix.wav", mix, subtype="PCM_16")
    audio_io.encode_mp3(rd / "mix.wav", rd / "mix.mp3")
    peaks = {
        "out": audio_io.peaks(mix, 3000),
        "vocals": audio_io.peaks(out["vocals"], 3000),
        "daf": audio_io.peaks(out["daf"] + out["claps"], 3000),
        "duration_out": round(mix.shape[1] / config.SR, 3),
    }
    _write_json(rd / "peaks.json", peaks)
    source_peaks(job_dir, gate=st.get("gate", True) is not False)

    # sections in output time for the UI
    tl = out["timeline"]
    sec_out = []
    for s in plan["sections"]:
        bars_in = [b for b in tl if b["section"] == s["id"]]
        if bars_in:
            sec_out.append({**s, "out_t0": round(bars_in[0]["t0"], 3), "out_t1": round(bars_in[-1]["t0"] + bars_in[-1]["L"], 3)})
        else:
            sec_out.append({**s, "out_t0": None, "out_t1": None})
    if plan.get("intro_bars"):
        added = [b for b in tl if b["section"] == "added"]
        sec_out.insert(0, {"id": "added", "kind": "intro", "name": "مقدمة دف (مضافة)", "level": added[0]["level"],
                           "level_name": arranger.LEVEL_NAMES[added[0]["level"]], "claps": False, "gap": True,
                           "out_t0": round(added[0]["t0"], 3), "out_t1": round(added[-1]["t0"] + added[-1]["L"], 3), "added": True,
                           "trimmed_bars": 0, "t0": None, "t1": None})
    result = {
        "plan_summary": plan["summary"], "family": plan["family"], "family_name": plan["family_name"],
        "groove_match": plan.get("groove_match"),
        "kit": plan["kit"], "clap_set": plan.get("clap_set"), "clap_name": plan.get("clap_name", ""),
        "settings": st, "sections": sec_out, "runs": out["runs"],
        "duration_out": round(min(out["duration"], mix.shape[1] / config.SR), 2), "loudness": out["loudness"],
        "bars_out": [{"t0": round(b["t0"], 3), "L": round(b["L"], 3), "level": b["level"], "claps": b["claps"],
                      "fill": b["fill"]} for b in tl],
        "rendered_at": time.time(), "gains": gains or {}, "engine": ENGINE,
        "voices": "lead" in out, "by_voice": arranger.voices_split(an) is not None,
    }
    if meta.get("has_video"):
        result["video_ready"] = False
    _write_json(rd / "result.json", result)
    p(1.0, "done")
    return result


def render_trial(job_dir: Path, kit: str = "", family: str = "") -> dict:
    """Another daf tried on the finished song, to compare with the current one while it plays:
    the same song, cuts, voices and settings, with another daf sound (``kit``) and/or rhythm
    (``family``). Only the daf and the claps are made (render/trial/), on the same time line, at
    the volume the current daf has against the voice. Nothing of the current version changes."""
    rd = job_dir / "render"
    res = _read_json(rd / "result.json")
    an = _read_json(job_dir / "analysis.json")
    st = arranger.merged_settings(res.get("settings"))
    st["kit"] = kit or res.get("kit") or "auto"
    st["family"] = family or res.get("family") or "auto"
    if st.get("beat_shift"):
        an = shift_beats(an, int(st["beat_shift"]))
    lib = library.load()
    plan = arranger.make_plan(an, lib, st)
    tl, _ = renderer.build_timeline(an, plan)
    n_out = sf.info(str(rd / "daf.flac")).frames
    daf, claps = renderer.render_percussion(tl, plan, lib, n_out)
    lv = float((res.get("loudness") or {}).get("vocals_lufs", -20.0))
    daf, claps, _ = renderer.balance_percussion(daf, claps, lv, plan.get("balance"))
    td = rd / "trial"
    td.mkdir(exist_ok=True)
    audio_io.save(td / "daf.flac", daf)
    audio_io.save(td / "claps.flac", claps)
    info = {"kit": plan["kit"], "family": plan["family"], "family_name": plan["family_name"],
            "clap_set": plan.get("clap_set"), "clap_name": plan.get("clap_name", ""),
            "of": res.get("rendered_at"), "made": time.time()}
    _write_json(td / "trial.json", info)
    return info


def suggest_daf(job_dir: Path, tried: list[str] | None = None) -> dict | None:
    """Another daf that suits the finished song (see arranger.suggest_daf)."""
    res = _read_json(job_dir / "render" / "result.json")
    an = _read_json(job_dir / "analysis.json")
    st = arranger.merged_settings(res.get("settings"))
    return arranger.suggest_daf(an, library.load(), st, res.get("family") or "", [str(x) for x in (tried or [])][:100])


def add_voices(job_dir: Path, progress=None) -> dict:
    """The lead singer apart from his group, for a song made before they were apart. Runs by itself
    when such a song opens: the separation on the song's voice, who sings in each bar (kept for the
    next arrangement), and the two voices of the finished song for the mixer. The daf, the claps
    and the cuts stay exactly as they are. Returns {"two": the song has two voices}."""
    p = progress or (lambda frac, step: None)
    voc = audio_io.load(job_dir / "vocals_src.flac")
    lead_p = job_dir / "lead_src.flac"
    if lead_p.exists():
        lead = audio_io.load(lead_p)
    else:
        p(0.1, "voices")
        lead = separation.separate_lead(voc, progress=lambda f: p(0.1 + 0.7 * f, "voices"))
        audio_io.save(lead_p, lead)
    n = voc.shape[1]
    lead = lead[:, :n] if lead.shape[1] >= n else np.pad(lead, ((0, 0), (0, n - lead.shape[1])))
    an_p = job_dir / "analysis.json"
    an = _read_json(an_p)
    if not an.get("voices"):
        p(0.85, "voices")
        analysis.measure_voices(voc, lead, an)
        _write_json(an_p, an)
    rd = job_dir / "render"
    res_p = rd / "result.json"
    if res_p.exists() and (rd / "vocals.flac").exists():
        res = _read_json(res_p)
        st = res.get("settings") or {}
        if st.get("beat_shift"):
            an = shift_beats(an, int(st["beat_shift"]))
        voc_out = audio_io.load(rd / "vocals.flac")
        lead_out = renderer.lead_for_result(lead, an, res["runs"], voc_out.shape[1], gate=st.get("gate", True) is not False)
        audio_io.save(rd / "lead.flac", lead_out)
        audio_io.save(rd / "back.flac", (voc_out - lead_out).astype(np.float32))
        res["voices"] = True
        _write_json(res_p, res)
    p(1.0, "done")
    return {"two": arranger.two_voices(an)}


def voice(job_dir: Path, gate: bool = True, save: bool = False) -> np.ndarray:
    """The singing voice alone, in the song's own time: the music is removed and the leftover music in
    long pauses is cleaned, like in the result. Saved as voice.flac for the page where the user marks
    the silences and the cuts (it plays the voice only, never the music)."""
    out = job_dir / "voice.flac"
    if out.exists():
        return audio_io.load(out)
    from pedalboard import HighpassFilter, Pedalboard

    an = _read_json(job_dir / "analysis.json")
    v = audio_io.load(job_dir / "vocals_src.flac")
    if gate:
        v = v * renderer.gate_envelope(an, v.shape[1])[None, :]
    v = Pedalboard([HighpassFilter(cutoff_frequency_hz=70)])(v.astype(np.float32), config.SR)
    loud = renderer.lufs(v)
    if loud > -60:
        v = v * 10 ** (float(np.clip(-16.0 - loud, -12.0, 18.0)) / 20)
    v = renderer.limit(v.astype(np.float32), -1.0)
    if save:
        audio_io.save(out, v, subtype="PCM_16")
    return v


def source_peaks(job_dir: Path, gate: bool = True) -> dict:
    """Waveforms of the original song and of the voice alone (the song's own time), for the page."""
    p = job_dir / "peaks_src.json"
    out = _read_json(p) if p.exists() else {}
    if "src" in out and "voc" in out:
        return out
    if "src" not in out:
        out["src"] = audio_io.peaks(audio_io.load(job_dir / "source.wav"), 3000)
    try:
        out["voc"] = audio_io.peaks(voice(job_dir, gate=gate), 3000)
    except Exception as e:  # noqa: BLE001 - only a drawing aid
        log.warning("voice peaks failed: %s", e)
    out["duration"] = _read_json(job_dir / "meta.json")["duration"]
    _write_json(p, out)
    return out


def marking_files(job_dir: Path, gate: bool = True) -> None:
    """What the marking page needs before any daf is made: the voice to listen to, and the waveforms."""
    voice(job_dir, gate=gate, save=True)
    source_peaks(job_dir, gate=gate)


def plan_preview(job_dir: Path, settings: dict | None = None) -> dict:
    """What the daf would do with these settings and marks: which bars stay and at what level, in the
    song's own seconds. No sound is made, so it is instant: the page redraws it while the user marks.
    Raises ValueError (an Arabic message) when the marks would leave nothing of the song."""
    an = _read_json(job_dir / "analysis.json")
    st = arranger.merged_settings(settings)
    if st.get("beat_shift"):
        an = shift_beats(an, int(st["beat_shift"]))
    plan = arranger.make_plan(an, library.load(), st)
    dur = an["duration"]
    words = plan["settings"].get("words") or []
    bars, total = [], 0.0
    for pb in plan["bars"]:
        b = an["bars"][pb["i"]]
        a, z = max(0.0, b["t0"]), min(dur, b["t1"])
        if z - a < 0.05:
            continue
        bars.append([round(a, 3), round(z, 3), int(bool(pb["keep"])), int(pb["level"]), int(bool(pb["claps"]))])
        if pb["keep"]:
            total += sum(p1 - p0 for p0, p1, _ in wordcut.pieces(b["t0"], b["t1"], words)) if words else b["t1"] - b["t0"]
    lens = [b["t1"] - b["t0"] for b in an["bars"]]
    bar_len = float(np.median(lens)) if lens else 2.0
    total += plan["intro_bars"] * bar_len
    sections = [{"id": x["id"], "kind": x["kind"], "name": x["name"], "t0": x["t0"], "t1": x["t1"],
                 "level": x.get("level", 0)} for x in plan["sections"]]
    return {"bars": bars, "sections": sections, "duration": dur, "duration_out": round(min(total, dur + 60), 2),
            "intro_bars": plan["intro_bars"], "bar_seconds": round(bar_len, 3), "summary": plan["summary"],
            "marks": plan["settings"]["marks"], "words": words}


def refine_word(job_dir: Path, a: float, b: float, soft: str = "auto") -> dict:
    """The cut for a word the user selected (see words.refine): instant, from the voice's loudness
    and the song's beats."""
    an = _read_json(job_dir / "analysis.json")
    return wordcut.refine(wordcut.envelope(job_dir), wordcut.beat_list(an), a, b, soft, an["duration"])


def lead_voice(job_dir: Path, gate: bool = True) -> bool:
    """The lead singer alone, made exactly like voice.flac (same gate, filter and volume), saved as
    lead_voice.flac: the editor plays the whole voice with the lead (or his group) taken out where
    the user silenced it. False when the song has no lead singer apart."""
    out = job_dir / "lead_voice.flac"
    if out.exists():
        return True
    if not (job_dir / "lead_src.flac").exists():
        return False
    from pedalboard import HighpassFilter, Pedalboard

    an = _read_json(job_dir / "analysis.json")
    v = audio_io.load(job_dir / "vocals_src.flac")
    lead = audio_io.load(job_dir / "lead_src.flac")
    n = v.shape[1]
    lead = lead[:, :n] if lead.shape[1] >= n else np.pad(lead, ((0, 0), (0, n - lead.shape[1])))
    hp = Pedalboard([HighpassFilter(cutoff_frequency_hz=70)])
    if gate:
        g = renderer.gate_envelope(an, n)[None, :]
        v, lead = v * g, lead * g
    v = hp(v.astype(np.float32), config.SR)
    lead = hp(lead.astype(np.float32), config.SR)
    loud = renderer.lufs(v)  # the same volume as voice.flac, so the group is voice - lead
    gain = 10 ** (float(np.clip(-16.0 - loud, -12.0, 18.0)) / 20) if loud > -60 else 1.0
    audio_io.save(out, np.clip(lead * gain, -1.0, 1.0).astype(np.float32), subtype="PCM_16")
    return True


def editor_files(job_dir: Path, gate: bool = True) -> dict:
    """What the editor needs: the voice in the song's own time (to draw it close up and to listen
    to the joins), the lead singer alone when the song has him apart, and the beats."""
    marking_files(job_dir, gate=gate)
    wordcut.envelope(job_dir)
    an = _read_json(job_dir / "analysis.json")
    try:
        # a lead singer with a group clear enough to tell apart (the same test as the mixer's two volumes)
        two = arranger.two_voices(an) and lead_voice(job_dir, gate=gate)
    except Exception as e:  # noqa: BLE001 - the editor still works without silencing one voice
        log.warning("lead voice failed: %s", e)
        two = False
    return {"beats": [round(float(x), 3) for x in wordcut.beat_list(an)], "meter": an.get("meter", 4),
            "duration": an["duration"], "two_voices": two}


def shift_beats(an: dict, shift: int) -> dict:
    """Manual correction: move every bar start by ``shift`` beats."""
    import copy

    an = copy.deepcopy(an)
    bars = an["bars"]
    meter = an["meter"]
    beats = [bt for b in bars for bt in b["beats"]] + [bars[-1]["t1"]]
    s = shift % meter
    if s == 0:
        return an
    nb = []
    for i in range(len(bars) - 1):
        j = i * meter + s
        b = dict(bars[i])
        b["t0"] = beats[j]
        b["t1"] = beats[j + meter] if j + meter < len(beats) else bars[i + 1]["t1"]
        b["beats"] = beats[j: j + meter]
        nb.append(b)
    for k, b in enumerate(nb):
        b["i"] = k
    an["bars"] = nb
    gaps = []
    for g in an["gaps"]:
        g = dict(g)
        g["end_bar"] = min(g["end_bar"], len(nb))
        g["bars"] = g["end_bar"] - g["start_bar"]
        if g["bars"] > 0:
            gaps.append(g)
    an["gaps"] = gaps
    return an


def export_video(job_dir: Path, src: Path) -> Path:
    rd = job_dir / "render"
    res = _read_json(rd / "result.json")
    runs = res.get("runs") or []
    mix = rd / "mix.wav"
    total = sf.info(str(mix)).duration
    out = rd / "video.mp4"
    audio_io.mux_video(src, mix, out, pieces=[tuple(r[:3]) for r in runs] or [(0.0, total, 0.0)], total=total)
    return out
