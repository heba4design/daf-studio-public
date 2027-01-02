"""Places where a loud instrument (a mizmar, usually) is left in the singing voice: suggestions for the
editor, which the user listens to and silences with one press (the whole voice there, the daf plays on).

Where the voice model let a mizmar through, the voice sounds like the music at that moment: the tones
of the voice (400 Hz - 6 kHz) and the tones of the music line up, and the music is at least as loud as
the voice. A voice singing over the music does not line up like that, and in a song without music
the music part is only the voice's faint echo (far quieter than the voice), so neither is marked.
Suggestions only: nothing is silenced unless the user chooses it.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import scipy.ndimage as ndi

from . import audio_io, config

N_FFT = 4096
HOP = 1024
ALIKE = 0.5          # how alike the tones of the voice and of the music are (0..1)
VOICE_DB = -40.0     # something is heard in the voice (under its loud moments)
MIN_LEN = 0.5        # seconds: shorter places are left alone
JOIN = 0.3           # places closer than this become one


def find(job_dir: Path) -> list[list[float]]:
    """[[t0, t1], ...] in the song's own seconds (made once, kept in mizmar.json)."""
    p = job_dir / "mizmar.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))["places"]
    import librosa

    voc = audio_io.load(job_dir / "vocals_src.flac").mean(axis=0)
    inst = audio_io.load(job_dir / "instrumental_src.flac").mean(axis=0)
    n = min(len(voc), len(inst))
    V = np.abs(librosa.stft(voc[:n], n_fft=N_FFT, hop_length=HOP))
    I = np.abs(librosa.stft(inst[:n], n_fft=N_FFT, hop_length=HOP))
    Vh, _ = librosa.decompose.hpss(V, margin=2.0)
    Ih, _ = librosa.decompose.hpss(I, margin=2.0)
    f = librosa.fft_frequencies(sr=config.SR, n_fft=N_FFT)
    band = (f > 400) & (f < 6000)
    v, i = Vh[band], Ih[band]
    ev, ei = np.linalg.norm(v, axis=0), np.linalg.norm(i, axis=0)
    alike = (v * i).sum(axis=0) / (ev * ei + 1e-9)
    ref = float(np.percentile(ev, 95)) or 1.0
    hit = (alike > ALIKE) & (ev > ref * 10 ** (VOICE_DB / 20)) & (ei >= ev)
    fr = HOP / config.SR
    hit = ndi.binary_closing(hit, np.ones(max(1, int(JOIN / fr))))
    lab, _ = ndi.label(hit)
    places = []
    for sl in ndi.find_objects(lab):
        a, b = sl[0].start * fr, sl[0].stop * fr
        if b - a >= MIN_LEN and float(alike[sl[0]].mean()) > ALIKE + 0.03:
            places.append([round(a, 2), round(b, 2)])
    p.write_text(json.dumps({"places": places}), encoding="utf-8")
    return places
