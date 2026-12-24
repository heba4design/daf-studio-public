"""Audio file helpers: decode anything with ffmpeg, read/write WAV/FLAC, encode MP3."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from . import config

_NO_WINDOW = 0x08000000 if hasattr(subprocess, "STARTUPINFO") else 0  # CREATE_NO_WINDOW on Windows


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=_NO_WINDOW)


def probe(path: str | Path) -> dict:
    """Return {'duration': float, 'has_video': bool, 'has_audio': bool}."""
    r = _run([config.FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
              "-of", "json", str(path)])
    if r.returncode != 0:
        raise RuntimeError("تعذّر قراءة الملف: " + r.stderr.strip()[:300])
    info = json.loads(r.stdout or "{}")
    types = [s.get("codec_type") for s in info.get("streams", [])]
    dur = float(info.get("format", {}).get("duration") or 0.0)
    return {"duration": dur, "has_video": "video" in types, "has_audio": "audio" in types}


def decode(src: str | Path, dst_wav: str | Path, sr: int = config.SR) -> Path:
    """Decode any audio/video file to stereo 16-bit WAV at ``sr``."""
    dst_wav = Path(dst_wav)
    r = _run([config.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn",
              "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(dst_wav)])
    if r.returncode != 0 or not dst_wav.exists():
        raise RuntimeError("تعذّر فك ترميز الملف الصوتي: " + r.stderr.strip()[:300])
    return dst_wav


def load(path: str | Path, sr: int = config.SR) -> np.ndarray:
    """Read audio as float32 array of shape (2, n)."""
    y, file_sr = sf.read(str(path), dtype="float32", always_2d=True)
    y = y.T
    if y.shape[0] == 1:
        y = np.repeat(y, 2, axis=0)
    elif y.shape[0] > 2:
        y = y[:2]
    if file_sr != sr:
        import soxr

        y = soxr.resample(y.T, file_sr, sr, quality="HQ").T.astype(np.float32)
    return np.ascontiguousarray(y)


def save(path: str | Path, y: np.ndarray, sr: int = config.SR, subtype: str | None = None) -> Path:
    """Write (2, n) or (n,) audio. Format from extension (.wav float, .flac 24-bit)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = y.T if y.ndim == 2 else y
    if path.suffix.lower() == ".flac":
        sf.write(str(path), np.clip(data, -1.0, 1.0), sr, subtype=subtype or "PCM_24")
    else:
        sf.write(str(path), data, sr, subtype=subtype or "FLOAT")
    return path


def encode_mp3(src_wav: str | Path, dst: str | Path, bitrate: str = "320k") -> Path:
    dst = Path(dst)
    r = _run([config.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src_wav),
              "-c:a", "libmp3lame", "-b:a", bitrate, str(dst)])
    if r.returncode != 0:
        raise RuntimeError("تعذّر إنشاء ملف MP3: " + r.stderr.strip()[:300])
    return dst


def video_duration(path: str | Path) -> float:
    """Length of the first video stream (falls back to the file length)."""
    r = _run([config.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=duration:format=duration", "-of", "json", str(path)])
    info = json.loads(r.stdout or "{}") if r.returncode == 0 else {}
    for s in info.get("streams", []):
        try:
            d = float(s.get("duration"))
        except (TypeError, ValueError):
            continue
        if d > 0:
            return d
    return float(info.get("format", {}).get("duration") or 0.0)


def mux_video(video_src: str | Path, audio_wav: str | Path, dst: str | Path,
              pieces: list[tuple[float, float, float]], total: float) -> Path:
    """Put the new audio on the original video, cut exactly like the audio so lips stay in sync.

    ``pieces``: [(source start, source end, output start), ...] -- the parts of the song that
    were kept and where each one starts in the new version. Output time that has no picture of
    its own (the daf intro before the song, a cut, the closing hit) holds the nearest frame.
    ``total``: length of the new audio; the video is made exactly that long.
    """
    dst = Path(dst)
    vdur = video_duration(video_src)
    segs, cursor = [], 0.0
    for a, b, o in pieces:
        a2, b2 = max(0.0, float(a)), min(float(b), vdur)
        if b2 - a2 < 0.04:
            continue
        place = float(o) + (a2 - float(a))
        segs.append((a2, b2, max(0.0, place - cursor)))
        cursor = max(cursor, place) + (b2 - a2)
    if not segs:
        raise RuntimeError("ما لقينا صورة في الفيديو تطابق الصوت")
    common = [config.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_src), "-i", str(audio_wav)]
    tail = ["-c:a", "aac", "-b:a", "256k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(dst)]
    if len(segs) == 1 and segs[0][0] < 0.02 and segs[0][2] < 0.02 and total <= vdur + 0.05:
        # nothing cut, nothing added in front: keep the original picture untouched
        r = _run([*common, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", *tail])
        if r.returncode == 0:
            return dst
    parts = []
    end_pad = max(0.0, total - cursor) + 1.0
    for i, (a, b, gap) in enumerate(segs):
        # one tpad per piece for the held frames in front (and after the last piece): a second
        # tpad further down the chain gets the timestamps of its padding wrong
        stop = f":stop_mode=clone:stop_duration={end_pad:.3f}" if i == len(segs) - 1 else ""
        parts.append(f"[0:v]trim=start={a:.4f}:end={b:.4f},setpts=PTS-STARTPTS,"
                     f"tpad=stop_mode=clone:stop_duration=1,trim=duration={b - a:.4f},setpts=PTS-STARTPTS,"
                     f"tpad=start_mode=clone:start_duration={gap:.4f}{stop}[v{i}]")
    concat = "".join(f"[v{i}]" for i in range(len(segs)))
    fc = ";".join(parts) + f";{concat}concat=n={len(segs)}:v=1:a=0[vout]"
    base = [*common, "-filter_complex", fc, "-map", "[vout]", "-map", "1:a:0", "-pix_fmt", "yuv420p"]
    r = _run([*base, "-c:v", "h264_nvenc", "-preset", "p5", "-cq", "21", *tail])
    if r.returncode != 0:  # no NVIDIA encoder: CPU
        r = _run([*base, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", *tail])
    if r.returncode != 0:
        raise RuntimeError("تعذّر دمج الفيديو: " + r.stderr.strip()[:300])
    return dst


def peaks(y: np.ndarray, n_points: int = 3000) -> list[float]:
    """Max-abs envelope for drawing a waveform (values 0..1)."""
    m = np.abs(y).max(axis=0) if y.ndim == 2 else np.abs(y)
    if m.size == 0:
        return []
    n_points = max(1, min(n_points, m.size))
    edges = np.linspace(0, m.size, n_points + 1, dtype=np.int64)
    out = np.maximum.reduceat(m, edges[:-1])
    top = float(out.max()) or 1.0
    return [round(float(v) / top, 3) for v in out]
