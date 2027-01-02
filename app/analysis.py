"""Musical analysis of a song.

Measures everything the arranger needs:
  * beat grid, downbeats, bars, tempo, meter, feel (straight / triplet)
  * loudness curves (mix, vocals, instrumental)
  * vocal activity and syllable speed (تسارع الكلمات)
  * silences left after removing the music (intro / mid / outro gaps)
  * song sections (verse / chorus-like) by self-similarity + energy
  * free-rhythm parts (موال) where a daf would sound wrong
"""
from __future__ import annotations

import logging

import librosa
import numpy as np
import scipy.ndimage as ndi
import scipy.signal as sps

from . import config

log = logging.getLogger("daf.analysis")

ASR = 22050
HOP = 256
FPS = ASR / HOP

_beat_model = {"obj": None}


# ----------------------------------------------------------------------------- helpers
def mono_asr(y: np.ndarray, sr: int = config.SR) -> np.ndarray:
    m = y.mean(axis=0) if y.ndim == 2 else y
    m = m.astype(np.float32)
    if sr != ASR:
        m = librosa.resample(m, orig_sr=sr, target_sr=ASR, res_type="soxr_hq")
    return m


def rms_lin(y: np.ndarray, frame: int = 2048) -> np.ndarray:
    return librosa.feature.rms(y=y, frame_length=frame, hop_length=HOP, center=True)[0]


def to_db(x, floor=1e-7):
    return 20.0 * np.log10(np.maximum(x, floor))


def robust_norm(x: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    ref = x[mask] if mask is not None and mask.any() else x
    lo, hi = np.percentile(ref, 10), np.percentile(ref, 90)
    if hi - lo < 1e-9:
        return np.full_like(x, 0.5, dtype=float)
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def clean_runs(mask: np.ndarray, min_on: int, min_off: int) -> np.ndarray:
    """Close gaps shorter than ``min_off`` then drop blips shorter than ``min_on``."""
    m = mask.astype(bool).copy()
    if min_off > 0:
        m = ndi.binary_closing(m, structure=np.ones(min_off, bool)) | m
    if min_on > 0:
        m = ndi.binary_opening(m, structure=np.ones(min_on, bool))
    return m


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[(start, end_exclusive)] of True runs."""
    if mask.size == 0:
        return []
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return list(zip(starts.tolist(), ends.tolist()))


# ----------------------------------------------------------------------------- beats
def _beat_this():
    """(Audio2Frames, minimal Postprocessor): frame activations are kept for the beat strength per bar."""
    if _beat_model["obj"] is None:
        import torch
        from beat_this.inference import Audio2Frames
        from beat_this.model.postprocessor import Postprocessor

        dev = config.torch_device()
        _beat_model["obj"] = (Audio2Frames(checkpoint_path="final0", device=dev, float16=False),
                              Postprocessor(type="minimal"))
    return _beat_model["obj"]


BEAT_FPS = 50  # Beat This! frame rate


def beat_frames(y: np.ndarray):
    """Beat This! (beat, downbeat) logits at 50 fps, or None if the model is not available."""
    try:
        import torch

        a2f, _ = _beat_this()
        with torch.inference_mode():
            return a2f(y, ASR)
    except Exception as e:  # pragma: no cover - fallback path
        log.warning("Beat This! failed (%s)", e)
        return None


def _sigmoid(x) -> np.ndarray:
    import torch

    return torch.sigmoid(torch.as_tensor(x).float()).cpu().numpy().astype(float)


def _comb(act: np.ndarray, t: np.ndarray, period: float, start: float, end: float, n_ph: int = 24) -> tuple[float, float]:
    """(best mean activation on a regular beat line of ``period`` over [start, end), its phase)."""
    g = np.arange(start, end - 1e-9, period)
    if len(g) < 3:
        return 0.0, 0.0
    ph = np.linspace(0.0, period, n_ph, endpoint=False)
    sc = np.interp(g[None, :] + ph[:, None], t, act).mean(axis=1)
    k = int(np.argmax(sc))
    return float(sc[k]), float((start + ph[k]) % period)


def _refine_period(act: np.ndarray, period: float, fps: float = BEAT_FPS) -> float:
    """The beat period (s) near ``period`` where the activations line up best.

    The tempo estimate works on whole frames (at 50 a second, a period of 28 or 29 frames: 107 or
    103 BPM), and a tempo 2 % off drifts away from the song within a few bars. First 20-second
    windows (each with its own phase, so a slow drift of the singer does not hide the tempo), then
    the whole song, very finely."""
    t = np.arange(len(act)) / fps
    T = float(t[-1])
    starts = np.arange(0.0, max(T - 20.0, 0.0) + 1e-9, 10.0)
    best, bp = -1.0, period
    for p in period * np.linspace(0.96, 1.04, 161):
        tot = sum(_comb(act, t, p, s0, min(s0 + 20.0, T))[0] for s0 in starts)
        if tot > best:
            best, bp = tot, float(p)
    best = -1.0
    for p in bp * np.linspace(0.997, 1.003, 121):
        sc = _comb(act, t, p, 0.0, T, 48)[0]
        if sc > best:
            best, period = sc, float(p)
    return period


def _locked_grid(act: np.ndarray, period: float, fps: float = BEAT_FPS) -> np.ndarray:
    """A regular beat line at ``period`` on its best phase, nudged a little (at most 15 % of a beat,
    smoothed over 8-second windows) where the singer pulls or pushes the tempo."""
    t = np.arange(len(act)) / fps
    T = float(t[-1])
    ph = _comb(act, t, period, 0.0, T, 48)[1]
    base = np.arange(ph, T, period)
    shifts = np.linspace(-0.15 * period, 0.15 * period, 15)
    centers = np.arange(0.0, T + 4.0, 4.0)
    off = np.full(len(centers), np.nan)
    for i, c in enumerate(centers):
        m = (base >= c - 4.0) & (base < c + 4.0)
        if m.sum() >= 4:
            vals = np.interp(base[m][None, :] + shifts[:, None], t, act).mean(axis=1)
            if vals.max() > 0.1:
                off[i] = shifts[int(np.argmax(vals))]
    good = ~np.isnan(off)
    if not good.any():
        return base
    off = np.interp(np.arange(len(off)), np.flatnonzero(good), off[good])
    off = ndi.uniform_filter1d(ndi.median_filter(off, size=3), size=3)
    return base + np.interp(base, centers, off)


def _steady_beats(act: np.ndarray, dact: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One steady tempo through the beat activations (singing alone: the model is less sure, so
    instead of keeping only its confident peaks, the steadiest beat line is found).

    When the singer keeps one tempo (the best tempo of most 30-second stretches agrees within 1 %)
    that the dynamic program cannot keep (it counts in whole frames: at 50 a second, 28 or 29
    frames are 107 or 103 BPM), the tempo is measured finely and the beat line locked on it (small
    nudges only), so it does not drift off the song. Otherwise the dynamic program, as before."""
    tempo = float(librosa.feature.tempo(onset_envelope=act, sr=BEAT_FPS, hop_length=1, start_bpm=100, max_tempo=200)[0])
    p0 = 60.0 / tempo
    t = np.arange(len(act)) / BEAT_FPS
    T = float(t[-1])
    wins = [max((_comb(act, t, p, s0, s0 + 30.0)[0], p) for p in p0 * np.linspace(0.95, 1.05, 201))[1]
            for s0 in np.arange(0.0, T - 30.0 + 1e-9, 30.0)]
    med = float(np.median(wins)) if wins else p0
    steady = len(wins) < 2 or float(np.mean(np.abs(np.asarray(wins) / med - 1.0) <= 0.01)) >= 0.6
    fine = _refine_period(act, med) if steady else p0
    step = round(p0 * BEAT_FPS) / BEAT_FPS  # the beat length the dynamic program can keep
    if steady and abs(step / fine - 1.0) > 0.01:
        bt = _locked_grid(act, fine)
    else:
        _, bt = librosa.beat.beat_track(onset_envelope=act, sr=BEAT_FPS, hop_length=1, bpm=tempo, tightness=400,
                                        trim=False, units="time")
        bt = np.asarray(bt, float)
    if len(bt) < 8:
        return bt, bt
    fr = np.clip(np.round(bt * BEAT_FPS).astype(int), 0, len(dact) - 1)
    ph = int(np.argmax([dact[fr[p::4]].mean() if len(fr[p::4]) else 0.0 for p in range(4)]))
    return bt, bt[ph::4]


def low_attack_scores(beats: np.ndarray, y: np.ndarray, meter: int = 4) -> np.ndarray:
    """Mean low-frequency (dum) attack strength on each beat phase of the bar."""
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=ASR, n_fft=2048)
    low = np.log1p(S[freqs < 180].sum(axis=0))
    low_on = np.maximum(0.0, np.diff(low, prepend=low[0]))
    fr = np.clip(librosa.time_to_frames(beats, sr=ASR, hop_length=HOP), 0, len(low_on) - 1)
    vals = np.array([low_on[max(0, f - 3): f + 4].max() for f in fr])
    return np.array([vals[p::meter].mean() if len(vals[p::meter]) else 0.0 for p in range(meter)])


def compound_pulses(beats: np.ndarray, ibi: float, per: int, y: np.ndarray, down_idx: np.ndarray) -> np.ndarray:
    """The 6/8 pulse (the dotted quarter) from the tracker's beats.

    ``per``: tracker beats in one pulse (3 when it followed the eighths, 2 when it followed half a
    pulse). The tracker may change what it follows for a while (a break, a free passage), and
    after that the pulse would slip by an eighth if it were counted once for the whole song. So
    the beats are split into unbroken stretches, each with its own count (from its own beat
    length) and its own pulse: the beat with the strongest attacks, low dum attacks first, and
    where the tracker heard bar starts."""
    if per <= 1 or len(beats) < 2 * per:
        return beats
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=ASR, n_fft=2048)
    low = np.log1p(S[freqs < 180].sum(axis=0))
    low_on = np.maximum(0.0, np.diff(low, prepend=low[0]))
    oenv = librosa.onset.onset_strength(y=y, sr=ASR, hop_length=HOP)
    fr = np.clip(librosa.time_to_frames(beats, sr=ASR, hop_length=HOP), 0, len(low_on) - 1)
    lo = np.array([low_on[max(0, f - 3): f + 4].max() for f in fr])
    on = np.array([oenv[max(0, f - 2): min(len(oenv), f + 3)].max() for f in fr])
    vote = np.zeros(len(beats))
    vote[down_idx[(down_idx >= 0) & (down_idx < len(beats))]] = 1.0

    r = np.diff(beats) / ibi
    k_int = np.maximum(1, np.floor(per / np.maximum(r, 1e-6) + 0.5)).astype(int)
    runs = []  # [first interval, last interval + 1, beats per pulse]
    for i, k in enumerate(k_int):
        if runs and runs[-1][2] == k:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1, int(k)])
    merged = []
    for a, b, k in runs:
        if merged and b - a < 2 * per:
            merged[-1][1] = b
        else:
            merged.append([a, b, k])
    if len(merged) > 1 and merged[0][1] - merged[0][0] < 2 * per:
        merged[1][0] = merged[0][0]
        merged.pop(0)

    out = []
    for a, b, k in merged:
        idx = np.arange(a, b + 1)
        if k <= 1:
            out.extend(beats[idx])
            continue
        def norm(v):
            m = np.array([v[idx[p::k]].mean() if len(idx[p::k]) else 0.0 for p in range(k)])
            return m / (m.max() + 1e-9)
        vt = np.array([vote[idx[p::k]].sum() for p in range(k)])
        score = 1.5 * norm(lo) + norm(on) + (vt / vt.sum() if vt.sum() else vt)
        out.extend(beats[idx[int(np.argmax(score))::k]])
    out = np.unique(np.round(np.asarray(out, float), 4))
    pulse = per * ibi
    keep = [out[0]]
    for t in out[1:]:
        if t - keep[-1] >= 0.45 * pulse:
            keep.append(t)
    return np.asarray(keep)


def downbeat_phase(beats: np.ndarray, y: np.ndarray, meter: int = 4) -> int:
    """Pick which beat starts the bar: the one with the strongest low-frequency attacks."""
    return int(np.argmax(low_attack_scores(beats, y, meter)))


def track_beats(y_rhythm: np.ndarray, steady: bool = False, frames=None) -> tuple[np.ndarray, np.ndarray, str]:
    """Beats and downbeats (seconds). Beat This! on GPU, librosa as fallback.

    ``steady``: singing without music -- one steady tempo through the model's activations.
    ``frames``: logits from :func:`beat_frames` when they were already computed."""
    try:
        fr = frames if frames is not None else beat_frames(y_rhythm)
        if fr is not None:
            bl, dl = fr
            if steady:
                beats, downbeats = _steady_beats(_sigmoid(bl), _sigmoid(dl))
                method = "beat_this_steady"
            else:
                beats, downbeats = _beat_this()[1](bl, dl)
                method = "beat_this"
            beats, downbeats = np.asarray(beats, float), np.asarray(downbeats, float)
            if len(beats) >= 8:
                return beats, downbeats, method
    except Exception as e:  # pragma: no cover - fallback path
        log.warning("Beat This! failed (%s); using librosa", e)
    y_p = librosa.effects.percussive(y_rhythm, margin=2.0)
    oenv = librosa.onset.onset_strength(y=y_p, sr=ASR, hop_length=HOP)
    _, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=ASR, hop_length=HOP, trim=False, units="time")
    beats = np.asarray(beats, float)
    if len(beats) < 8:
        beats = np.arange(0.0, len(y_rhythm) / ASR, 0.5)
    ph = downbeat_phase(beats, y_rhythm)
    return beats, beats[ph::4], "librosa"


def _tactus_ibi(beats: np.ndarray) -> float:
    """Beat period that covers most of the song (duration-weighted median of the intervals)."""
    ibis = np.sort(np.diff(beats))
    c = np.cumsum(ibis)
    return float(ibis[np.searchsorted(c, c[-1] / 2)])


def _regular_beats(beats: np.ndarray, ibi: float, duration: float) -> np.ndarray:
    """One beat per tactus over [0, duration].

    Beat trackers sometimes switch to double time (or half time) for a few bars; those
    stretches are folded back to the song's main beat level, doubled detections are
    dropped and missed beats are filled in, following the local tempo.
    """
    ibis = np.diff(beats)
    local = np.array([np.median(ibis[max(0, i - 4): i + 5]) for i in range(len(ibis))])

    def ref_at(i: int) -> float:
        loc = local[min(max(i, 0), len(local) - 1)]
        if loc < 0.66 * ibi:
            return 2.0 * loc
        if loc > 1.6 * ibi:
            return loc / 2.0
        return loc

    out = [float(beats[0])]
    for i in range(1, len(beats)):
        ref = ref_at(i - 1)
        gap = beats[i] - out[-1]
        if gap < 0.7 * ref:
            continue
        n = int(round(gap / ref))
        start = out[-1]
        for k in range(1, n):
            out.append(start + gap * k / n)
        out.append(float(beats[i]))
    first, last = ref_at(0), ref_at(len(beats))
    while out[0] > 0.0:
        out.insert(0, out[0] - first)
    while out[-1] < duration + last:
        out.append(out[-1] + last)
    return np.asarray(out)


def build_bars(beats: np.ndarray, downbeats: np.ndarray, duration: float, y_rhythm: np.ndarray, half: bool = False,
               meter_hint: str = "auto"):
    """Regular bar grid covering [0, duration], built on the beat sequence.

    Beat This! beats are reliable, but on Arabic daf rhythms its downbeats often jump
    between 2, 3 and 4 beats apart. So every bar holds exactly ``meter`` beats, and the bar
    phase is a vote over all detected downbeats (low-frequency dum attacks break ties).

    ``half``: the tracker locked on the double tempo (a slow song over a busy riq): keep every
    other beat.

    A song in 6/8 (or 12/8): the tracker follows its eighth notes and finds bars of three quick
    beats. Then the real pulse is the dotted quarter (three eighths): each bar holds four of those
    pulses, each split in three (a triplet feel), at the song's calm pulse.

    ``meter_hint``: the user's choice: "4" (a 4/4 song), "68" (a 6/8 song: the pulse is found on
    the beats the tracker gave), or "auto".

    Returns (t0[B], t1[B], beat_times[B, meter], meter, bpm, compound).
    """
    beats = np.unique(np.round(np.asarray(beats, float), 4))
    if len(beats) < 4:
        beats = np.arange(0.0, max(duration, 2.0), 0.5)
    downbeats = np.asarray(downbeats, float)
    ibi = _tactus_ibi(beats)

    def nearest_idx(grid: np.ndarray, tol: float) -> np.ndarray:
        if not len(downbeats):
            return np.zeros(0, int)
        j = np.clip(np.searchsorted(grid, downbeats), 1, len(grid) - 1)
        j = np.where(np.abs(grid[j - 1] - downbeats) < np.abs(grid[j] - downbeats), j - 1, j)
        ok = np.abs(grid[j] - downbeats) < tol
        return np.unique(j[ok])

    # tempo sanity: quarter-note beats between 55 and 170 BPM
    if (half or 60.0 / ibi > 170) and len(beats) >= 8:
        idx = nearest_idx(beats, 0.3 * ibi)
        ph = int(np.argmax(np.bincount(idx % 2, minlength=2))) if len(idx) else 0
        beats, ibi = beats[ph::2], ibi * 2
    elif 60.0 / ibi < 55:
        beats, ibi = np.sort(np.concatenate([beats, (beats[:-1] + beats[1:]) / 2])), ibi / 2
    beats = _regular_beats(beats, ibi, duration)
    ibi = float(np.median(np.diff(beats)))

    # meter: 3 only when the downbeats clearly say so; daf songs are almost always in 4
    idx = nearest_idx(beats, 0.3 * ibi)
    gaps = np.diff(idx)
    hist = np.bincount(gaps[(gaps >= 2) & (gaps <= 8)], minlength=9) if len(gaps) else np.zeros(9, int)
    three, four = hist[3] + hist[6], hist[2] + hist[4] + hist[8]
    meter = 3 if three >= 4 and three > 2 * four else 4
    if meter_hint == "4":
        meter = 4

    # phase: majority of the detected downbeats; low-frequency attacks when it is unclear
    votes = np.bincount(idx % meter, minlength=meter).astype(float) if len(idx) else np.zeros(meter)
    if votes.sum() >= 4 and votes.max() >= 0.6 * votes.sum():
        phase = int(np.argmax(votes))
    else:
        low = low_attack_scores(beats, y_rhythm, meter)
        low = low / (low.max() + 1e-9)
        share = votes / votes.sum() if votes.sum() else votes
        phase = int(np.argmax(share + low))

    compound = meter_hint == "68" or (meter_hint == "auto" and meter == 3 and 60.0 / ibi >= 125.0)
    if compound:
        # tracker beats in one 6/8 pulse: the eighths (3), half a pulse (2) or the pulse itself (1)
        per = 3 if meter == 3 else (2 if 60.0 / ibi >= 80.0 else 1)
        pulses = compound_pulses(beats, ibi, per, y_rhythm, nearest_idx(beats, 0.3 * ibi))
        pulses = _regular_beats(pulses, per * ibi, duration)
        pidx = nearest_idx(pulses, 0.3 * ibi)
        v4 = np.bincount(pidx % 4, minlength=4).astype(float) if len(pidx) else np.zeros(4)
        low4 = low_attack_scores(pulses, y_rhythm, 4)
        score4 = (v4 / v4.sum() if v4.sum() else v4) + low4 / (low4.max() + 1e-9)
        beats, ibi, meter, phase = pulses, float(np.median(np.diff(pulses))), 4, int(np.argmax(score4))

    L = meter * ibi
    starts = list(beats[phase::meter])
    while starts[0] > 0.0:
        starts.insert(0, starts[0] - L)
    while starts[-1] < duration:
        starts.append(starts[-1] + L)
    bounds = np.asarray(starts)
    t0, t1 = bounds[:-1], bounds[1:]

    bt = np.zeros((len(t0), meter))
    for i, (a, b) in enumerate(zip(t0, t1)):
        inside = beats[(beats > a + 0.15 * ibi) & (beats < b - 0.15 * ibi)]
        if len(inside) == meter - 1:
            bt[i] = np.concatenate([[a], inside])
        else:
            bt[i] = np.linspace(a, b, meter + 1)[:-1]
    bpm = 60.0 * meter / float(np.median(np.diff(bounds)))
    return t0, t1, bt, meter, float(bpm), compound


def groove_profile(y_inst: np.ndarray, t0: np.ndarray, t1: np.ndarray, bar_beats: np.ndarray,
                   duration: float, steps: int) -> dict | None:
    """Where the ORIGINAL song's percussion hits inside the bar (16 or 12 steps).

    low = kick / bass attacks (dum-like), high = snare / clap / hi-hat attacks (tak-like),
    measured on the removed music. The arranger uses it to pick the daf groove that is
    closest to the song's own rhythm.
    """
    if bar_beats.shape[1] != 4 or len(t0) < 8:
        return None
    S = np.abs(librosa.stft(y_inst, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=ASR, n_fft=2048)

    def attacks(mask):
        e = np.log1p(100.0 * S[mask].sum(axis=0) / (S[mask].sum(axis=0).max() + 1e-9))
        return np.maximum(0.0, np.diff(e, prepend=e[0]))

    low, high = attacks(freqs < 150), attacks((freqs > 1500) & (freqs < 9000))
    sub = steps // 4
    pl, ph, n = np.zeros(steps), np.zeros(steps), 0
    for i in range(len(t0)):
        if t0[i] < 0 or t1[i] > duration:
            continue
        edges = list(bar_beats[i]) + [t1[i]]
        times = [edges[k] + (edges[k + 1] - edges[k]) * j / sub for k in range(4) for j in range(sub)]
        fr = np.clip(librosa.time_to_frames(np.array(times), sr=ASR, hop_length=HOP), 0, len(low) - 1)
        lo = np.array([low[max(0, f - 2): f + 3].max() for f in fr])
        hi = np.array([high[max(0, f - 2): f + 3].max() for f in fr])
        if lo.max() < 0.05 and hi.max() < 0.05:
            continue  # no music in this bar
        pl += lo / (lo.max() + 1e-9)
        ph += hi / (hi.max() + 1e-9)
        n += 1
    if n < 8:
        return None
    pl, ph = pl / n, ph / n
    clarity = float(np.mean([(v.max() - v.mean()) / (v.max() + 1e-9) for v in (pl, ph)]))
    return {"steps": steps, "low": np.round(pl, 3).tolist(), "high": np.round(ph, 3).tolist(),
            "bars": n, "clarity": round(clarity, 3)}


def detect_feel(oenv: np.ndarray, bar_beats: np.ndarray, t1: np.ndarray) -> str:
    """'triplet' if sub-beat onsets fall on thirds of the beat, else 'straight'."""
    duplet, triplet = [], []
    n = len(oenv)
    for i, bb in enumerate(bar_beats):
        edges = list(bb) + [t1[i]]
        for k in range(len(bb)):
            a, b = edges[k], edges[k + 1]
            d = b - a
            for frac, lst in ((0.25, duplet), (0.5, duplet), (0.75, duplet), (1 / 3, triplet), (2 / 3, triplet)):
                f = int(round((a + frac * d) * FPS))
                if 0 <= f < n:
                    lst.append(oenv[max(0, f - 1): f + 2].max())
    if not duplet or not triplet:
        return "straight"
    return "triplet" if np.mean(triplet) > 1.25 * np.mean(duplet) else "straight"


# ----------------------------------------------------------------------------- sections
def laplacian_labels(feat_harm: np.ndarray, feat_timbre: np.ndarray, kmax: int = 6) -> np.ndarray:
    """Structural segmentation (McFee & Ellis 2014) on bar-synchronous features."""
    from scipy.sparse.csgraph import laplacian
    from sklearn.cluster import KMeans

    B = feat_harm.shape[1]
    if B < 12:
        return np.zeros(B, int)
    R = librosa.segment.recurrence_matrix(feat_harm, width=2, mode="affinity", sym=True)
    R = ndi.median_filter(R, size=(1, 3))
    path = np.sum(np.diff(feat_timbre, axis=1) ** 2, axis=0)
    sigma = np.median(path) + 1e-9
    ps = np.exp(-path / sigma)
    Rp = np.diag(ps, 1) + np.diag(ps, -1)
    deg_p, deg_r = Rp.sum(1), R.sum(1)
    mu = deg_p.dot(deg_p + deg_r) / (np.sum((deg_p + deg_r) ** 2) + 1e-9)
    A = mu * R + (1 - mu) * Rp
    L = laplacian(A, normed=True)
    evals, evecs = np.linalg.eigh(L)
    evecs = ndi.median_filter(evecs, size=(3, 1))
    kmax = min(kmax, B // 4)
    if kmax < 2:
        return np.zeros(B, int)
    gaps = np.diff(evals[: kmax + 1])
    k = int(np.argmax(gaps[1:]) + 2) if len(gaps) > 1 else 2
    k = max(2, min(k, kmax))
    cn = np.cumsum(evecs**2, axis=1) ** 0.5
    X = evecs[:, :k] / (cn[:, k - 1: k] + 1e-9)
    return KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)


def smooth_labels(labels: np.ndarray, min_len: int = 2) -> np.ndarray:
    lab = labels.copy()
    changed = True
    while changed:
        changed = False
        rr = []
        s = 0
        for i in range(1, len(lab) + 1):
            if i == len(lab) or lab[i] != lab[s]:
                rr.append((s, i))
                s = i
        for j, (a, b) in enumerate(rr):
            if b - a < min_len and len(rr) > 1:
                left = lab[rr[j - 1][0]] if j > 0 else None
                right = lab[rr[j + 1][0]] if j + 1 < len(rr) else None
                lab[a:b] = left if left is not None else right
                changed = True
                break
    return lab


def speech_like(y_voc: np.ndarray, t0: np.ndarray, t1: np.ndarray, check: np.ndarray, duration: float,
                thr_db: float) -> np.ndarray:
    """Per bar: True when the voice there is talking, not singing.

    A sung note holds a steady pitch (even in a free mawwal), speech glides from syllable to
    syllable. Measured with pYIN on the vocal stem, only for the bars in ``check``."""
    sr16, hop = 16000, 320
    B = len(t0)
    out = np.zeros(B, bool)
    segs: list[list[float]] = []
    for i in np.flatnonzero(check):
        a, b = max(0.0, float(t0[i])), min(duration, float(t1[i]))
        if b - a < 0.3:
            continue
        if segs and a - segs[-1][1] < 0.05:
            segs[-1][1] = b
        else:
            segs.append([a, b])
    for a, b in segs:
        y = librosa.resample(y_voc[int(a * ASR): int(b * ASR)], orig_sr=ASR, target_sr=sr16)
        if len(y) < 2048:
            continue
        f0, voiced, _ = librosa.pyin(y, fmin=70, fmax=900, sr=sr16, frame_length=1024, hop_length=hop)
        db = 20 * np.log10(librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0] + 1e-9)
        n = min(len(f0), len(db))
        st = np.where(voiced[:n], 12 * np.log2(np.maximum(np.nan_to_num(f0[:n], nan=1.0), 1.0)), np.nan)
        stable = np.zeros(n, bool)
        if n >= 5:
            w = np.lib.stride_tricks.sliding_window_view(st, 5)
            fin = np.all(np.isfinite(w), axis=1)
            spread = np.full(len(w), np.inf)
            spread[fin] = w[fin].max(axis=1) - w[fin].min(axis=1)
            stable[2:n - 2] = spread < 0.6
        on = db[:n] > thr_db
        for i in np.flatnonzero(check):
            if t1[i] <= a or t0[i] >= b:
                continue
            fa, fb = int(max(0.0, t0[i] - a) * sr16 / hop), int(min(b - a, t1[i] - a) * sr16 / hop)
            m = on[fa:fb]
            if m.sum() < 15:  # under 0.3 s of voice
                continue
            s = stable[fa:fb]
            longest, r = 0, 0
            for x in s:
                r = r + 1 if x else 0
                longest = max(longest, r)
            # singing is almost all held vowels (voiced, steady pitch, notes of 0.15 s and more);
            # talking stops for consonants and glides: two of the three signs are enough
            votes = (float(voiced[:n][fa:fb][m].mean()) < 0.85) + (float(s[m].mean()) < 0.22) \
                + (longest * hop / sr16 < 0.12)
            out[i] = votes >= 2
    return out


def held_note_share(y_voc: np.ndarray, duration: float) -> float:
    """Share of the singing held on long notes (0.3 s and more, steady pitch), measured on three
    20-second samples. Tarab and slow songs hold notes (~0.2-0.3); dabke and pop sing short ones (~0.1)."""
    sr16, hop = 16000, 320
    shares = []
    for c in (0.3, 0.5, 0.7):
        a = max(0.0, c * duration - 10.0)
        y = librosa.resample(y_voc[int(a * ASR): int((a + 20.0) * ASR)], orig_sr=ASR, target_sr=sr16)
        if len(y) < sr16 * 3:
            continue
        f0, voiced, _ = librosa.pyin(y, fmin=70, fmax=900, sr=sr16, frame_length=1024, hop_length=hop)
        db = 20 * np.log10(librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0] + 1e-9)
        n = min(len(f0), len(db))
        on = db[:n] > np.percentile(db[:n], 95) - 30
        st = np.where(voiced[:n], 12 * np.log2(np.maximum(np.nan_to_num(f0[:n], nan=1.0), 1.0)), np.nan)
        if n < 5 or not on.any():
            continue
        w = np.lib.stride_tricks.sliding_window_view(st, 5)
        fin = np.all(np.isfinite(w), axis=1)
        spread = np.full(len(w), np.inf)
        spread[fin] = w[fin].max(axis=1) - w[fin].min(axis=1)
        stable = np.zeros(n, bool)
        stable[2:n - 2] = spread < 0.6
        held, r = 0, 0
        for x in np.append(stable, False):
            if x:
                r += 1
            else:
                if r * hop / sr16 >= 0.3:
                    held += r
                r = 0
        shares.append(held / max(1, int(on.sum())))
    return float(np.mean(shares)) if shares else 0.0


def windowed_syllable_rate(syl: np.ndarray, act: np.ndarray, win: float = 2.0) -> float:
    """Median sung syllables per second over 2-second windows that have singing."""
    n = int(win * FPS)
    rates = []
    for a in range(0, len(act), n):
        on = float(act[a:a + n].mean()) if a < len(act) else 0.0
        if on > 0.12:
            k = np.count_nonzero((syl >= a) & (syl < a + n))
            rates.append(k / (win * max(on, 0.25)))
    return float(np.median(rates)) if rates else 0.0


def smooth_states(st: np.ndarray, min_len: dict[int, int]) -> np.ndarray:
    """Runs shorter than ``min_len[state]`` bars take the stronger of their two neighbours."""
    st = np.asarray(st, int).copy()
    n = len(st)
    for _ in range(6):
        changed = False
        i = 0
        while i < n:
            j = i
            while j < n and st[j] == st[i]:
                j += 1
            if j - i < min_len.get(int(st[i]), 1) and (i > 0 or j < n):
                nb = [int(st[i - 1])] if i > 0 else []
                nb += [int(st[j])] if j < n else []
                st[i:j] = max(nb)
                changed = True
            i = j
        if not changed:
            break
    return st


def bar_beat_strength(act: np.ndarray, bar_beats: np.ndarray) -> np.ndarray:
    """Mean Beat This! activation on each bar's beats (0..1): how clearly a beat is felt there."""
    out = np.zeros(len(bar_beats))
    for i, bt in enumerate(bar_beats):
        fr = np.round(np.asarray(bt) * BEAT_FPS).astype(int)
        vals = [act[max(0, f - 2): f + 3].max() for f in fr if 0 <= f < len(act)]
        out[i] = float(np.mean(vals)) if vals else 0.0
    return out


def percussion_states(dr_db: np.ndarray, mix_db: np.ndarray, inside: np.ndarray) -> tuple[bool, np.ndarray]:
    """Where the ORIGINAL song's percussion plays, per bar: 2 = playing, 1 = light, 0 = none.

    ``dr_db``: loudness of the percussion stem (darbuka, riq, drums, claps…) in each bar.
    Returns (the song has percussion at all, states)."""
    B = len(dr_db)
    st = np.full(B, 2, int)
    if not inside.any():
        return False, st
    ref = float(np.percentile(dr_db[inside], 90))
    ref_mix = float(np.percentile(mix_db[inside], 90))
    has = ref - ref_mix > -24.0 and float(np.mean(dr_db[inside] > ref - 9.0)) >= 0.2
    if not has:
        return False, st
    st = np.where(dr_db >= ref - 9.0, 2, np.where(dr_db >= ref - 17.0, 1, 0))
    idx = np.flatnonzero(inside)
    st[: idx[0]] = st[idx[0]]          # grid bars before / after the audio follow their neighbour
    st[idx[-1] + 1:] = st[idx[-1]]
    return True, smooth_states(st, {0: 2, 1: 4, 2: 2})


# ----------------------------------------------------------------------------- who sings, and where lines break
def voice_parts(y_voc: np.ndarray, y_lead: np.ndarray, act: np.ndarray, t0: np.ndarray, t1: np.ndarray,
                vocal_bar: np.ndarray, ref: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Who sings in each bar: -1 = nobody, 0 = the lead singer alone, 1 = the lead with the group
    singing behind him, 2 = the group leads (it answers him, or sings alone).

    ``y_lead`` is the lead singer alone; the group is the rest of the vocals. Measured mostly on
    the first half of the bar, where the daf would change. Returns (state, group share 0..1,
    group level in dB against the singing's reference level)."""
    e_l = rms_lin(y_lead) ** 2
    e_b = rms_lin(y_voc - y_lead) ** 2
    n = min(len(e_l), len(e_b), len(act))
    B = len(t0)
    share = np.full(B, np.nan)
    gdb = np.full(B, np.nan)
    for i in range(B):
        a, b = int(max(0.0, t0[i]) * FPS), min(n, int(t1[i] * FPS))
        if not vocal_bar[i] or b - a < 4:
            continue
        m = act[a:b]
        if m.sum() < int(0.15 * FPS):
            continue
        w = np.where(np.arange(a, b) < a + (b - a) / 2, 1.0, 0.35)[m]
        el, eb = float(np.sum(e_l[a:b][m] * w)), float(np.sum(e_b[a:b][m] * w))
        share[i] = eb / (el + eb + 1e-14)
        gdb[i] = 10 * np.log10(eb / w.sum() + 1e-14) - ref
    valid = ~np.isnan(share)
    raw = np.full(B, -1, int)
    raw[valid] = 0
    raw[valid & (np.nan_to_num(gdb, nan=-120.0) >= -21.0) & (np.nan_to_num(share) >= 0.04)] = 1
    raw[valid & (np.nan_to_num(share) >= 0.5)] = 2
    st = raw.copy()
    # an answer every other bar (call and response) is one stretch with the group, and a voice
    # change shorter than 3 bars does not count
    for a, b in runs(valid):
        seg = raw[a:b]
        m1 = ndi.uniform_filter1d((seg >= 1).astype(float), 3, mode="nearest") >= 0.5
        m2 = ndi.uniform_filter1d((seg == 2).astype(float), 3, mode="nearest") >= 0.5
        st[a:b] = smooth_states(np.where(m2, 2, np.where(m1, 1, 0)), {0: 3, 1: 3, 2: 3})
    return st, share, gdb


def voices_split(st: np.ndarray, inside: np.ndarray) -> int | None:
    """The clearest change of voices in the song, as the highest state that still gets the lighter
    daf: 0 = the lead alone is light, his group (behind him or answering) is strong; 1 = the lead
    always has voices behind him, the group leading is strong. None = no clear change of voices."""
    v = st[(st >= 0) & inside]
    if len(v) < 12:
        return None
    c = [int(np.sum(v == k)) for k in (0, 1, 2)]
    need = max(6, int(round(0.1 * len(v))))
    if c[0] >= need and c[1] + c[2] >= need:
        return 0
    if c[1] >= need and c[2] >= need:
        return 1
    return None


def phrase_breaks(voc_db: np.ndarray, act: np.ndarray, t0: np.ndarray, t1: np.ndarray, meter: int,
                  ref: float, need_voice: bool = False) -> np.ndarray:
    """How clearly the singing breaks (a breath or a pause) at the start of each bar, in dB (at most
    30): how far the voice drops below its level around there, from 2½ beats before the bar line to
    ½ beat after it (a line may start with a few words before the bar line). A sung line going on
    across the bar line gives about 0.

    ``need_voice``: one voice of several (the lead singer, or his group): it counts only where it
    sings near the bar line (a line of it ends or starts there), never where it is silent all along."""
    vs = ndi.uniform_filter1d(voc_db, size=max(1, int(0.05 * FPS)), mode="nearest")
    n = len(vs)
    out = np.zeros(len(t0))
    for i, T in enumerate(t0):
        beat = (t1[i] - T) / max(1, meter)
        a, b = max(0, int((T - 2.5 * beat) * FPS)), min(n, int((T + 0.5 * beat) * FPS))
        if b - a < 2:
            continue
        if need_voice and act[a:min(n, int((T + 1.0 * beat) * FPS))].sum() < int(0.1 * FPS):
            continue
        la, lb = max(0, int((T - 2.5) * FPS)), min(n, int((T + 2.5) * FPS))
        m = act[la:lb]
        local = float(np.median(voc_db[la:lb][m])) if m.sum() > 5 else ref - 30.0
        out[i] = min(30.0, max(0.0, local - float(vs[a:b].min())))
    return out


def measure_voices(vocals: np.ndarray, lead: np.ndarray, an: dict, sr: int = config.SR) -> dict:
    """Who sings in each bar of a song analysed before the lead singer and his group were apart:
    the same measure analyze() makes, on the bars that analysis found (its beats, sections and
    everything else stay as they are). Fills each bar's who / grp / grp_db, sharpens its line
    breaks with each voice, and sets an["voices"]. Returns ``an``."""
    y_voc = mono_asr(vocals, sr)
    y_lead = mono_asr(lead, sr)[: len(y_voc)]
    if len(y_lead) < len(y_voc):
        y_lead = np.pad(y_lead, (0, len(y_voc) - len(y_lead)))
    voc_db = to_db(rms_lin(y_voc))
    ref = float(np.percentile(voc_db, 95))
    act = clean_runs(voc_db > max(ref - 30.0, -55.0), min_on=int(0.12 * FPS), min_off=int(0.35 * FPS))
    bars = an["bars"]
    t0 = np.array([b["t0"] for b in bars], float)
    t1 = np.array([b["t1"] for b in bars], float)
    vocal_bar = np.array([bool(b.get("vocal")) for b in bars])
    edge = np.array([bool(b.get("edge")) for b in bars])
    duration = float(an["duration"])
    inside = (t1 > 0.5) & (t0 < duration - 0.5)
    meter = int(an.get("meter") or 4)
    who, share, gdb = voice_parts(y_voc, y_lead, act, t0, t1, vocal_bar, ref)
    split = voices_split(who, inside & ~edge)
    if all("brk" in b for b in bars):
        brk = np.array([float(b["brk"]) for b in bars])
    else:
        brk = phrase_breaks(voc_db, act, t0, t1, meter, ref)
    for y in (y_lead, y_voc - y_lead):
        v_db = to_db(rms_lin(y))
        v_ref = float(np.percentile(v_db, 95))
        v_act = clean_runs(v_db > max(v_ref - 30.0, -55.0), min_on=int(0.12 * FPS), min_off=int(0.35 * FPS))
        brk = np.maximum(brk, phrase_breaks(v_db, v_act, t0, t1, meter, v_ref, need_voice=True))
    for i, b in enumerate(bars):
        b["brk"] = round(float(brk[i]), 1)
        b["who"] = int(who[i])
        b["grp"] = None if np.isnan(share[i]) else round(float(share[i]), 3)
        b["grp_db"] = None if np.isnan(gdb[i]) else round(float(gdb[i]), 1)
    an["voices"] = {"split": split, "counts": {str(k): int(np.sum(who[inside & ~edge] == k)) for k in (0, 1, 2)}}
    return an


# ----------------------------------------------------------------------------- main
def analyze(mix: np.ndarray, vocals: np.ndarray, inst: np.ndarray, sr: int = config.SR, progress=None,
            drums: np.ndarray | None = None, meter: str = "auto", lead: np.ndarray | None = None) -> dict:
    """Full analysis. Inputs are (2, n) float arrays at ``sr``.

    ``drums``: percussion stem of the instrumental (Demucs), to follow where the original song's
    rhythm plays and where it stops.
    ``lead``: the lead singer alone (the rest of ``vocals`` is the group behind him), to follow
    who sings."""
    p = progress or (lambda f: None)
    duration = mix.shape[1] / sr
    y_mix, y_voc, y_inst = mono_asr(mix, sr), mono_asr(vocals, sr), mono_asr(inst, sr)

    r_mix, r_voc, r_inst = rms_lin(y_mix), rms_lin(y_voc), rms_lin(y_inst)
    voc_db, mix_db, inst_db = to_db(r_voc), to_db(r_mix), to_db(r_inst)
    nfr = len(r_mix)

    # acapella input (no instruments): beats must come from the vocals
    acapella = float(np.mean(r_inst**2)) < 0.01 * float(np.mean(r_voc**2) + 1e-12)
    y_rhythm = y_mix if not acapella else y_voc
    p(0.1)

    # vocal activity and sung syllables (how fast the words come)
    oenv_voc = librosa.onset.onset_strength(y=y_voc, sr=ASR, hop_length=HOP, fmax=5000, n_mels=80)
    ref = np.percentile(voc_db, 95)
    thr = max(ref - 30.0, -55.0)
    act = clean_runs(voc_db > thr, min_on=int(0.12 * FPS), min_off=int(0.35 * FPS))
    syl = librosa.onset.onset_detect(onset_envelope=oenv_voc, sr=ASR, hop_length=HOP, units="frames",
                                     delta=0.08, wait=int(0.09 * FPS))
    syl = syl[(syl < nfr) & act[np.minimum(syl, nfr - 1)]]

    frames = beat_frames(y_rhythm)
    beats, downbeats, method = track_beats(y_rhythm, steady=acapella, frames=frames)
    # a slow sung melody over a fast pulse: the tracker locked on the double tempo -> half time
    ub = np.unique(np.round(np.asarray(beats, float), 4))
    bpm0 = 60.0 / _tactus_ibi(ub) if len(ub) >= 4 else 0.0
    syl_rate0 = windowed_syllable_rate(syl, act)
    held0 = None
    half = False
    if 118.0 <= bpm0 <= 170.0 and 0 < syl_rate0 < 1.9:
        # slow words over a fast pulse: tarab holds long notes (half time), dabke does not
        held0 = held_note_share(y_voc, duration)
        half = held0 >= 0.18
    meter_hint = meter if meter in ("4", "68") else "auto"
    if meter_hint == "68":
        half = False  # the 6/8 pulse is found on the tracker's own beats
    t0, t1, bar_beats, meter, bpm, compound = build_bars(beats, downbeats, duration, y_rhythm, half=half,
                                                         meter_hint=meter_hint)
    p(0.35)

    # onset envelopes
    oenv_rhythm = librosa.onset.onset_strength(y=y_inst if not acapella else y_voc, sr=ASR, hop_length=HOP)
    feel = "triplet" if compound else detect_feel(oenv_rhythm, bar_beats, t1)
    inst_on = librosa.onset.onset_detect(onset_envelope=oenv_rhythm, sr=ASR, hop_length=HOP, units="frames",
                                         delta=0.1, wait=int(0.06 * FPS))
    p(0.5)

    # per-bar features
    B = len(t0)
    f0 = np.clip((t0 * FPS).astype(int), 0, nfr)
    f1 = np.clip((t1 * FPS).astype(int), 0, nfr)
    feats = {k: np.zeros(B) for k in ("active", "voc_db", "mix_db", "inst_db", "syl", "perc", "pulse")}
    bt_frames = np.clip((bar_beats * FPS).astype(int), 0, max(0, len(oenv_rhythm) - 1))
    for i in range(B):
        a, b = f0[i], max(f0[i] + 1, f1[i])
        if a >= nfr:
            feats["voc_db"][i] = feats["mix_db"][i] = feats["inst_db"][i] = -120.0
            continue
        dur = (t1[i] - t0[i])
        feats["active"][i] = act[a:b].mean()
        feats["voc_db"][i] = 10 * np.log10(np.mean(r_voc[a:b] ** 2) + 1e-14)
        feats["mix_db"][i] = 10 * np.log10(np.mean(r_mix[a:b] ** 2) + 1e-14)
        feats["inst_db"][i] = 10 * np.log10(np.mean(r_inst[a:b] ** 2) + 1e-14)
        n_syl = np.count_nonzero((syl >= a) & (syl < b))
        feats["syl"][i] = n_syl / (dur * max(feats["active"][i], 0.25))
        feats["perc"][i] = np.count_nonzero((inst_on >= a) & (inst_on < b)) / meter
        seg = oenv_rhythm[a:b]
        on_beats = np.array([oenv_rhythm[max(0, f - 1): f + 2].max() for f in bt_frames[i]])
        feats["pulse"][i] = float(on_beats.mean() / (seg.mean() + 1e-6)) if seg.size else 0.0

    inside = (t1 > 0.5) & (t0 < duration - 0.5)
    vocal_bar = (feats["active"] > 0.12) & (feats["voc_db"] > thr - 6)

    # energy (0..1): loudness of the original + rhythmic density + vocal loudness
    energy = (0.55 * robust_norm(feats["mix_db"], inside) + 0.25 * robust_norm(feats["perc"], inside)
              + 0.20 * robust_norm(feats["voc_db"], vocal_bar))
    energy = ndi.uniform_filter1d(energy, size=2, mode="nearest")
    p(0.6)

    # structural labels on bar-synchronous chroma (harmony) + MFCC (timbre)
    bar_frames = np.unique(np.concatenate([[0], f0[(f0 > 0) & (f0 < nfr)], [nfr]]))
    labels = np.zeros(B, int)
    try:
        src = y_inst if not acapella else y_voc
        chroma = librosa.feature.chroma_stft(y=src, sr=ASR, hop_length=HOP * 2)
        mfcc = librosa.feature.mfcc(y=y_mix, sr=ASR, n_mfcc=13, hop_length=HOP * 2)
        bf2 = np.unique(np.clip(bar_frames // 2, 0, chroma.shape[1]))
        ch_s = librosa.util.sync(chroma, bf2, aggregate=np.median)
        mf_s = librosa.util.sync(mfcc, bf2, aggregate=np.mean)
        ch_s = np.vstack([ch_s, robust_norm(feats["mix_db"][: ch_s.shape[1]])[None, :] if ch_s.shape[1] <= B else ch_s[:1]])
        lab = laplacian_labels(ch_s, mf_s)
        # map sync segments (which start at frame 0) onto bars
        seg_starts = bf2[:-1] * 2
        for i in range(B):
            j = np.searchsorted(seg_starts, f0[i], side="right") - 1
            labels[i] = lab[min(max(j, 0), len(lab) - 1)]
        labels = smooth_labels(labels, 4 if B >= 24 else 2)
    except Exception as e:  # pragma: no cover
        log.warning("segmentation failed: %s", e)
    p(0.75)

    # where a beat is felt, and where the original song's percussion plays
    beat_str = bar_beat_strength(_sigmoid(frames[0]), bar_beats) if frames is not None else np.zeros(B)
    has_perc, perc_state, dr_db = False, np.full(B, 2, int), None
    if drums is not None and not acapella:
        r_dr = rms_lin(mono_asr(drums, sr))
        dr_db = np.array([10 * np.log10(np.mean(r_dr[f0[i]: max(f0[i] + 1, f1[i])] ** 2) + 1e-14)
                          if f0[i] < len(r_dr) else -120.0 for i in range(B)])
        has_perc, perc_state = percussion_states(dr_db, feats["mix_db"], inside)

    # where the song really starts and ends: a clip may open (or close) with silence, sound
    # effects or people talking. Those bars are "edges": not part of the song.
    speechy = np.zeros(B, bool)
    edge = np.zeros(B, bool)
    in_audio = t0 < duration - 0.05
    try:
        near_edges = vocal_bar & in_audio & ((t0 < 120.0) | (t1 > duration - 90.0))
        speechy = speech_like(y_voc, t0, t1, near_edges, duration, thr)
    except Exception as e:  # noqa: BLE001 - optional refinement
        log.warning("speech detection failed: %s", e)
    mix_ref = float(np.percentile(feats["mix_db"][inside], 90)) if inside.any() else -20.0
    if acapella:
        music_bar = np.zeros(B, bool)
    else:  # the band clearly plays: a strong beat, loud enough, with the song's percussion if it has any
        music_bar = (beat_str >= 0.8) & (feats["mix_db"] >= mix_ref - 20.0) & ((perc_state >= 1) | (not has_perc))
    # the song = the stretch with the most evidence (sung bars and band bars count +1, talking -1.5,
    # silence / effects -1): one misjudged bar cannot move where it starts or ends
    # (a voice over the band playing the song is left alone: it may be the song's own spoken intro)
    score = np.where(speechy, np.where(music_bar, 0.0, -1.5), np.where(vocal_bar | music_bar, 1.0, -1.0))
    score[~in_audio] = -1.0
    # once singing has started a stretch, evenly balanced bars do not end it: a quiet mawwal at
    # the start with music and no beat around it (+1 -1 +1 -1) stays with the song after it
    best, s_bar, e_bar, run, run_s, sung = 0.0, None, None, 0.0, 0, False
    for i in range(B):
        if run < 0 or (run == 0 and not sung):
            run, run_s, sung = 0.0, i, False
        run += score[i]
        sung = sung or score[i] > 0
        if run > best:
            best, s_bar, e_bar = run, run_s, i
    if s_bar is not None and best >= 4:
        aud = np.flatnonzero(in_audio)
        # an edge shorter than 2 bars or 3 seconds is more likely a misjudged first / last note: keep it
        if s_bar - aud[0] < 2 or t0[s_bar] < 3.0:
            s_bar = int(aud[0])
        if aud[-1] - e_bar < 2 or duration - t1[e_bar] < 3.0:
            e_bar = int(aud[-1])
        edge[:s_bar] = True
        edge[e_bar + 1:] = True
        edge &= in_audio
    else:
        s_bar, e_bar = None, None
    vocal_bar = vocal_bar & ~edge
    song_t = (float(max(0.0, t0[s_bar])), float(min(duration, t1[e_bar]))) if s_bar is not None and edge.any() \
        else (0.0, float(duration))

    # free rhythm (موال) = singing with no beat; noperc = singing while the original has no percussion
    free = np.zeros(B, bool)
    noperc = np.zeros(B, bool)
    pulse_conf = None

    def keep_free_runs(cand: np.ndarray) -> np.ndarray:
        """A free stretch counts at the start or end of the singing or next to a silence (2+ bars), or
        when it is long (6+ bars): a held note in the middle of a verse is not a mawwal."""
        out = np.zeros(B, bool)
        sung = np.flatnonzero(vocal_bar)
        if not len(sung):
            return out
        for a, b in runs(cand):
            edge = a <= sung[0] + 1 or b >= sung[-1] or not vocal_bar[max(0, a - 1)] or (b < B and not vocal_bar[b])
            if (edge and b - a >= 2) or b - a >= 6:
                # a few sung bars before an opening mawwal (or after a closing one) belong to it
                if a - sung[0] <= 3 and vocal_bar[sung[0]:a].all():
                    a = int(sung[0])
                if sung[-1] + 1 - b <= 3 and vocal_bar[b:sung[-1] + 1].all():
                    b = int(sung[-1]) + 1
                out[a:b] = True
        return out

    if acapella and frames is not None:
        vb = vocal_bar & inside
        pulse_conf = float(np.median(beat_str[vb])) if vb.any() else 0.0
        low = (vocal_bar & (beat_str < max(0.12, 0.45 * pulse_conf))).astype(int)
        free = keep_free_runs(vocal_bar & (smooth_states(low, {0: 2, 1: 2}) == 1))
    elif has_perc:
        noperc = vocal_bar & (perc_state == 0)
        if noperc.any():
            # is the singing itself free (موال) or still on a beat while the band rests?
            vf = beat_frames(y_voc)
            v_str = bar_beat_strength(_sigmoid(vf[0]), bar_beats) if vf is not None else np.zeros(B)
            free = noperc & keep_free_runs(noperc & (v_str < 0.25))
            noperc &= ~free
    elif not acapella:
        pulse_thr = np.percentile(feats["pulse"][vocal_bar & inside], 25) * 0.8 if (vocal_bar & inside).any() else 0
        cand = vocal_bar & (feats["pulse"] < max(pulse_thr, 1.15)) & (feats["perc"] < 0.75)
        for a, b in runs(cand):
            starts_section = a == 0 or not vocal_bar[max(0, a - 1)] or a <= int(np.argmax(vocal_bar))
            if b - a >= 2 and starts_section:
                free[a:b] = True

    # who sings (the lead singer alone, or his group with him / answering him), and how clearly the
    # singing breaks at each bar line: the daf changes its strength only where a sung line ends
    who, grp_share, grp_db, split = None, None, None, None
    if lead is not None:
        try:
            y_lead = mono_asr(lead, sr)[: len(y_voc)]
            if len(y_lead) < len(y_voc):
                y_lead = np.pad(y_lead, (0, len(y_voc) - len(y_lead)))
            who, grp_share, grp_db = voice_parts(y_voc, y_lead, act, t0, t1, vocal_bar, ref)
            split = voices_split(who, inside & ~edge)
        except Exception as e:  # noqa: BLE001 - optional refinement
            log.warning("voice parts failed: %s", e)
            who = None
    brk = phrase_breaks(voc_db, act, t0, t1, meter, ref)
    if who is not None:
        # with a group humming under the lead the whole voice hardly breaks: a line of the lead
        # or of his group ending (or starting) at the bar line is a break too
        try:
            for y in (y_lead, y_voc - y_lead):
                v_db = to_db(rms_lin(y))
                v_ref = float(np.percentile(v_db, 95))
                v_act = clean_runs(v_db > max(v_ref - 30.0, -55.0), min_on=int(0.12 * FPS), min_off=int(0.35 * FPS))
                brk = np.maximum(brk, phrase_breaks(v_db, v_act, t0, t1, meter, v_ref, need_voice=True))
        except Exception as e:  # noqa: BLE001 - optional refinement
            log.warning("voice breaks failed: %s", e)

    # silences = runs of non-vocal bars
    gaps = []
    vocal_idx = np.flatnonzero(vocal_bar)
    first_v = int(vocal_idx[0]) if len(vocal_idx) else B
    last_v = int(vocal_idx[-1]) if len(vocal_idx) else -1
    for a, b in runs(~vocal_bar):
        kind = "intro" if a <= 0 or b <= first_v else ("outro" if a > last_v else "mid")
        if kind == "intro":
            a = 0
        gaps.append({"start_bar": int(a), "end_bar": int(b), "bars": int(b - a), "kind": kind,
                     "seconds": round(float(min(t1[b - 1], duration) - max(t0[a], 0.0)), 2)})

    # vocal segments in seconds (used to gate leftovers in silences)
    vseg = [(round(a / FPS, 3), round(b / FPS, 3)) for a, b in runs(act)]

    # global character
    vb = vocal_bar & inside
    syl_med = float(np.median(feats["syl"][vb])) if vb.any() else 0.0
    perc_med = float(np.median(feats["perc"][inside])) if inside.any() else 0.0
    # mostly how fast the words come (a slow tarab song over a busy band is still calm), then tempo
    syl_score = float(np.clip((syl_med - 1.2) / 1.5, 0, 1))
    tempo_score = float(np.clip((bpm - 80) / 60, 0, 1))
    char_score = float(np.clip(0.5 * syl_score + 0.3 * tempo_score + 0.2 * min(perc_med / 2.5, 1), 0, 1))
    if acapella:
        char_score = float(np.clip(0.65 * syl_score + 0.35 * tempo_score, 0, 1))
    character = "calm" if char_score < 0.38 else ("energetic" if char_score > 0.62 else "medium")
    p(0.9)

    # compact curves for the UI (~4 points / second)
    step = max(1, int(FPS / 4))
    curves = {
        "hop": step / FPS,
        "voc_db": np.round(voc_db[::step], 1).tolist(),
        "mix_db": np.round(mix_db[::step], 1).tolist(),
    }

    bars = []
    for i in range(B):
        bars.append({
            "i": i, "t0": round(float(t0[i]), 4), "t1": round(float(t1[i]), 4),
            "beats": [round(float(x), 4) for x in bar_beats[i]],
            "vocal": bool(vocal_bar[i]), "active": round(float(feats["active"][i]), 3),
            "voc_db": round(float(feats["voc_db"][i]), 1), "mix_db": round(float(feats["mix_db"][i]), 1),
            "syl": round(float(feats["syl"][i]), 2), "perc": round(float(feats["perc"][i]), 2),
            "pulse": round(float(feats["pulse"][i]), 2), "energy": round(float(energy[i]), 3),
            "label": int(labels[i]), "free": bool(free[i]), "inside": bool(inside[i]),
            "beat": round(float(beat_str[i]), 2), "perc_state": int(perc_state[i]), "noperc": bool(noperc[i]),
            "edge": bool(edge[i]), "speech": bool(speechy[i]),
            "drums_db": round(float(dr_db[i]), 1) if dr_db is not None else None,
            "brk": round(float(brk[i]), 1),
        })
        if who is not None:
            bars[-1]["who"] = int(who[i])
            bars[-1]["grp"] = None if np.isnan(grp_share[i]) else round(float(grp_share[i]), 3)
            bars[-1]["grp_db"] = None if np.isnan(grp_db[i]) else round(float(grp_db[i]), 1)

    groove = None
    if not acapella:
        try:
            groove = groove_profile(y_inst, t0, t1, bar_beats, duration, 12 if feel == "triplet" else 16)
        except Exception as e:  # noqa: BLE001 - optional feature
            log.warning("groove profile failed: %s", e)

    return {
        "groove": groove, "orig_perc": bool(has_perc), "pulse_conf": pulse_conf, "half_time": half,
        "held_notes": round(held0, 3) if held0 is not None else None,
        "song_start": round(song_t[0], 2), "song_end": round(song_t[1], 2),
        "edge_lead": round(song_t[0], 2), "edge_tail": round(max(0.0, duration - song_t[1]), 2),
        "duration": round(duration, 3), "bpm": round(bpm, 1), "meter": int(meter), "feel": feel, "compound": bool(compound),
        "meter_hint": meter_hint,
        "beat_method": method, "acapella": bool(acapella), "character": character,
        "character_score": round(char_score, 3), "syllable_rate": round(syl_med, 2),
        "vocal_threshold_db": round(float(thr), 1), "bars": bars, "gaps": gaps,
        "vocal_segments": vseg, "curves": curves,
        # who sings: None = no lead / group stems; split = the highest «who» state that gets the
        # lighter daf (None: no clear change of voices in this song)
        "voices": None if who is None else {
            "split": split, "counts": {str(k): int(np.sum(who[inside & ~edge] == k)) for k in (0, 1, 2)}},
    }
