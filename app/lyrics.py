"""The words of the song, each with its time, written by a speech recognition model (Whisper large-v3,
on the graphics card when there is one) from the singing voice alone (the music already removed).

Times are the song's own seconds, like the editor's: the page maps them onto the finished song
through its ``runs``. The model is downloaded once (about 3 GB) the first time the words are asked
for, and let go after each song so the voice separation keeps the graphics card's memory.

Singing is harder than speech: long held notes, repeats and dialects. So the voice is cut into its
sung phrases first (nothing is sent where nobody sings, which is where such a model makes words up),
words said where the voice is silent are dropped, and the user can correct any word by hand.
"""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path

import numpy as np

from . import audio_io, config
from . import words as wordcut

log = logging.getLogger("daf.lyrics")

MODEL_ID = "openai/whisper-large-v3"
SR_ASR = 16000
MAX_SEG = 25.0      # seconds: one phrase sent to the model at a time (it reads 30 s at most)
GAP_JOIN = 0.5      # pauses shorter than this stay inside a phrase
PAD = 0.2           # a little before and after each phrase, so no word is cut
LINE_GAP = 0.7      # a pause this long starts a new line
# things such a model writes on music or silence (subtitle credits, "subscribe"...), never sung words
JUNK = re.compile(r"(اشترك|ترجمة|نانسي|قنقر|للمشاهدة|المشاهدة|القناة|موسيقى|♪|\[|\]|www\.|\.com)")
# a whole phrase that is only one of these is the model filling a hum or a breath
FILLER = {"شكرا", "شكراً", "شكرا لكم", "شكرا جزيلا", "مرحبا", "السلام عليكم", "في", "و", "يا"}


def _path(job_dir: Path) -> Path:
    return job_dir / "lyrics.json"


def load(job_dir: Path) -> dict | None:
    p = _path(job_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _save(job_dir: Path, data: dict) -> None:
    p = _path(job_dir)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def phrases(env: np.ndarray, duration: float) -> list[tuple[float, float]]:
    """The sung phrases: where the voice (leftover music removed) is heard, short pauses joined, long
    phrases split at their quietest moment so each fits the model."""
    hop = wordcut.HOP
    voiced = env[env > 1e-5]
    if not len(voiced):
        return []
    ref = float(np.percentile(voiced, 95))
    on = env > 0.06 * ref
    segs: list[list[float]] = []
    i, n = 0, len(on)
    while i < n:
        if not on[i]:
            i += 1
            continue
        j = i
        while j < n and on[j]:
            j += 1
        a, b = i * hop, j * hop
        if segs and a - segs[-1][1] < GAP_JOIN:
            segs[-1][1] = b
        else:
            segs.append([a, b])
        i = j
    out: list[tuple[float, float]] = []
    for a, b in segs:
        if b - a < 0.25:
            continue  # a click, not a word
        a, b = max(0.0, a - PAD), min(duration, b + PAD)
        while b - a > MAX_SEG:
            # the quietest moment between 10 s and MAX_SEG into the phrase
            i0, i1 = int((a + 10) / hop), int((a + MAX_SEG) / hop)
            k = i0 + int(np.argmin(env[i0:i1])) if i1 > i0 else i1
            cut = k * hop
            out.append((a, cut))
            a = cut
        out.append((a, b))
    return out


def _clean_words(chunks: list[dict], off: float, env: np.ndarray, ref: float, seg_end: float) -> list[dict]:
    hop = wordcut.HOP
    out: list[dict] = []
    for c in chunks:
        w = (c.get("text") or "").strip()
        ts = c.get("timestamp") or (None, None)
        if not w or ts[0] is None:
            continue
        t0 = off + float(ts[0])
        t1 = off + float(ts[1] if ts[1] is not None else ts[0] + 0.3)
        t1 = min(max(t1, t0 + 0.05), seg_end)
        if JUNK.search(w):
            continue
        i0, i1 = int(t0 / hop), max(int(t0 / hop) + 1, int(t1 / hop))
        if i0 >= len(env) or float(env[i0:i1].max(initial=0.0)) < 0.03 * ref:
            continue  # said where nobody sings: made up by the model
        out.append({"w": w, "t0": round(t0, 3), "t1": round(t1, 3)})
    # a phrase repeated over and over by the model (not by the singer): at most 6 of the same in a row
    kept: list[dict] = []
    for w in out:
        if len(kept) >= 6 and all(k["w"] == w["w"] for k in kept[-6:]):
            continue
        kept.append(w)
    return kept


def _lines(words: list[dict]) -> list[list[int]]:
    lines: list[list[int]] = []
    for i, w in enumerate(words):
        if lines and w["t0"] - words[lines[-1][-1]]["t1"] < LINE_GAP and len(lines[-1]) < 14:
            lines[-1].append(i)
        else:
            lines.append([i])
    return lines


def _model_path(progress) -> str:
    from huggingface_hub import snapshot_download

    try:
        return snapshot_download(MODEL_ID, local_files_only=True,
                                 allow_patterns=["*.json", "model.safetensors", "*.txt", "*.tiktoken"])
    except Exception:  # noqa: BLE001 - not here yet: downloaded once (about 3 GB)
        progress(0.02, "ينزّل نموذج الكلمات أول مرة (حوالي 3 جيجا)…")
        return snapshot_download(MODEL_ID, allow_patterns=["*.json", "model.safetensors", "*.txt", "*.tiktoken"])


def transcribe(job_dir: Path, progress=None) -> dict:
    """Write the words of the song (lyrics.json) and return them."""
    p = progress or (lambda frac, note=None: None)
    import torch
    from transformers import pipeline as hf_pipeline

    an = json.loads((job_dir / "analysis.json").read_text(encoding="utf-8"))
    dur = float(an["duration"])
    env = wordcut.envelope(job_dir)
    voiced = env[env > 1e-5]
    ref = float(np.percentile(voiced, 95)) if len(voiced) else 1.0
    segs = phrases(env, dur)
    path = _model_path(p)
    p(0.05, "يجهّز نموذج الكلمات…")
    cuda = torch.cuda.is_available()
    asr = hf_pipeline("automatic-speech-recognition", model=path, device="cuda:0" if cuda else "cpu",
                      dtype=torch.float16 if cuda else torch.float32, model_kwargs={"attn_implementation": "eager"})
    try:
        import soxr

        from . import pipeline as _pl

        v = _pl.voice(job_dir, gate=True)  # the voice alone, leftover music in pauses removed
        mono = v.mean(axis=0).astype(np.float32)
        y = soxr.resample(mono, config.SR, SR_ASR).astype(np.float32)
        words: list[dict] = []
        # one phrase at a time, greedy, and a cap on what one phrase can hold: the word times come from
        # the model's attention, which grows with every word it writes (8 GB cards run out otherwise)
        gen = {"language": "arabic", "task": "transcribe", "num_beams": 1, "max_new_tokens": 160}
        for k, (a, b) in enumerate(segs):
            clip = y[int(a * SR_ASR): int(b * SR_ASR)]
            try:
                o = asr({"raw": clip, "sampling_rate": SR_ASR}, return_timestamps="word", generate_kwargs=gen)
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache()
                continue  # this phrase stays without words, the rest go on
            got = _clean_words(o.get("chunks") or [], a, env, ref, b)
            if " ".join(w["w"] for w in got).strip(" .،!؟") in FILLER:
                got = []
            words += got
            p(0.08 + 0.9 * (k + 1) / max(1, len(segs)), None)
    finally:
        del asr
        if cuda:
            torch.cuda.empty_cache()
    words.sort(key=lambda w: w["t0"])
    data = {"model": MODEL_ID, "made": time.time(), "duration": dur, "words": words, "lines": _lines(words)}
    _save(job_dir, data)
    return data


def set_word(job_dir: Path, i: int, text: str) -> dict:
    """A word corrected by hand (an empty text takes it away)."""
    data = load(job_dir)
    if not data or not (0 <= i < len(data["words"])):
        raise ValueError("الكلمة غير موجودة")
    text = " ".join(str(text).split())[:60]
    w = data["words"][i]
    w.setdefault("orig", w["w"])
    if text:
        w["w"] = text
        if text == w.get("orig"):
            w.pop("orig")  # back as the model wrote it
    else:
        data["words"].pop(i)
        data["lines"] = _lines(data["words"])
    _save(job_dir, data)
    return data
