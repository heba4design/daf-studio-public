"""Paths and global settings for Daf Studio (استوديو الدف)."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = PROJECT_DIR / "web"
LIBRARY_DIR = PROJECT_DIR / "library"

# Heavy data (models, stems, jobs) lives outside OneDrive so it is not synced.
DATA_DIR = Path(os.environ.get("DAF_DATA_DIR", str(Path.home() / "daf-studio-data")))
JOBS_DIR = DATA_DIR / "jobs"
MODELS_DIR = Path(os.environ.get("DAF_MODELS_DIR", str(DATA_DIR / "models")))
CACHE_DIR = DATA_DIR / "cache"
LOGS_DIR = DATA_DIR / "logs"

for _d in (JOBS_DIR, MODELS_DIR, CACHE_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Keep every model cache in our data folder (not in AppData / OneDrive).
os.environ.setdefault("TORCH_HOME", str(MODELS_DIR / "torch"))
os.environ.setdefault("HF_HOME", str(MODELS_DIR / "hf"))
os.environ.setdefault("NUMBA_CACHE_DIR", str(CACHE_DIR / "numba"))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

SR = 44100  # working sample rate for all audio
HOST = os.environ.get("DAF_HOST", "127.0.0.1")
PORT = int(os.environ.get("DAF_PORT", "8765"))


def find_ffmpeg(name: str = "ffmpeg") -> str:
    """Locate ffmpeg/ffprobe: the copy the installer put in the data folder, PATH, or the winget folder."""
    own = DATA_DIR / "ffmpeg" / "bin" / f"{name}.exe"
    if own.is_file():
        return str(own)
    p = shutil.which(name)
    if p:
        return p
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        base = Path(local) / "Microsoft" / "WinGet" / "Packages"
        for cand in base.glob(f"Gyan.FFmpeg*/**/bin/{name}.exe"):
            return str(cand)
    raise RuntimeError(f"{name} غير موجود. شغّل ملف التثبيت (INSTALL) من جديد، أو ثبّته بالأمر: winget install Gyan.FFmpeg")


FFMPEG = find_ffmpeg("ffmpeg")
FFPROBE = find_ffmpeg("ffprobe")
# libraries that call ffmpeg by name find the same copy
os.environ["PATH"] = str(Path(FFMPEG).parent) + os.pathsep + os.environ.get("PATH", "")

_DEVICE: list[str] = []


def torch_device() -> str:
    """'cuda' when the graphics card really runs with this PyTorch build, else 'cpu'.

    A card that is too old for the build still says it is available, then fails on the first
    real work, so a tiny sum is tried once."""
    if not _DEVICE:
        dev = "cpu"
        try:
            import torch

            if torch.cuda.is_available():
                x = torch.ones(8, device="cuda")
                if float((x * 2).sum().item()) == 16.0:
                    dev = "cuda"
        except Exception:  # noqa: BLE001
            dev = "cpu"
        _DEVICE.append(dev)
    return _DEVICE[0]
