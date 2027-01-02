"""Source separation.

* Vocals   -> MelBand-Roformer (Kimberley Jensen), the best open vocal model
              (vocals SDR ~12.6 dB). Fallback / fast mode: Demucs htdemucs.
* Drums    -> Demucs htdemucs_ft (drums SDR ~10 dB), used to isolate daf + claps.
* Lead     -> BS-Roformer karaoke: the lead singer apart from the group (chorus) behind him,
              so the daf can follow who sings and the user can set each voice's volume.

Models are loaded once and kept on the GPU between jobs.
"""
from __future__ import annotations

import contextlib
import gc
import logging
import threading
from typing import Callable

import numpy as np

from . import config

log = logging.getLogger("daf.separation")

VOCAL_MODEL_HQ = "vocals_mel_band_roformer.ckpt"
# the lead singer apart from the group singing behind him (BS-Roformer karaoke by anvuew, ~204 MB):
# the most accurate open model for this (lead SDR ~10.2 dB on the MVSEP karaoke test)
LEAD_MODEL = "bs_roformer_karaoke_anvuew.ckpt"
_LOCK = threading.RLock()
_vocal_sep = {"name": None, "obj": None}
_lead_sep = {"obj": None}
_demucs = {}

ProgressFn = Callable[[float], None] | None


def device() -> str:
    return config.torch_device()


@contextlib.contextmanager
def _tqdm_progress(module, progress: ProgressFn, lo: float, hi: float):
    """Temporarily replace ``module.tqdm`` so loop progress reaches our job status."""
    if progress is None or not hasattr(module, "tqdm"):
        yield
        return
    original = module.tqdm

    def wrapper(iterable=None, *args, **kwargs):
        items = list(iterable) if iterable is not None else []
        total = max(1, len(items))
        for i, it in enumerate(items):
            progress(lo + (hi - lo) * i / total)
            yield it
        progress(hi)

    module.tqdm = wrapper
    try:
        yield
    finally:
        module.tqdm = original


def _vocal_separator(model: str):
    from audio_separator.separator import Separator

    if _vocal_sep["name"] != model:
        _vocal_sep["obj"] = None
        gc.collect()
        sep = Separator(
            log_level=logging.WARNING,
            model_file_dir=str(config.MODELS_DIR / "audio-separator"),
            output_dir=str(config.CACHE_DIR / "separator-tmp"),
            sample_rate=config.SR,
            use_autocast=device() == "cuda",
            normalization_threshold=1.0,
        )
        sep.load_model(model_filename=model)
        _vocal_sep.update(name=model, obj=sep)
    return _vocal_sep["obj"]


def _lead_separator():
    from audio_separator.separator import Separator

    if _lead_sep["obj"] is None:
        sep = Separator(
            log_level=logging.WARNING,
            model_file_dir=str(config.MODELS_DIR / "audio-separator"),
            output_dir=str(config.CACHE_DIR / "separator-tmp"),
            sample_rate=config.SR,
            use_autocast=device() == "cuda",
            normalization_threshold=1.0,
            # 2 overlapping windows instead of 4: twice as fast, the same result (checked on real songs)
            mdxc_params={"segment_size": 256, "override_model_segment_size": False, "batch_size": None,
                         "overlap": 2, "pitch_shift": 0},
        )
        sep.load_model(model_filename=LEAD_MODEL)
        _lead_sep["obj"] = sep
    return _lead_sep["obj"]


def separate_lead(voc: np.ndarray, progress: ProgressFn = None) -> np.ndarray:
    """The lead singer alone, (2, n) float32, out of the separated vocals ``voc`` (2, n).

    The group singing behind him (chorus) is the exact rest: ``voc - lead``."""
    voc = np.ascontiguousarray(voc, dtype=np.float32)
    with _LOCK:
        sep = _lead_separator()
        from audio_separator.separator.architectures import mdxc_separator

        with _tqdm_progress(mdxc_separator, progress, 0.0, 1.0):
            out = sep.separate_numpy(voc.T, config.SR)
        key = next(k for k in out if "vocal" in k.lower())
        lead = np.asarray(out[key], dtype=np.float32).T
        n = voc.shape[1]
        lead = lead[:, :n] if lead.shape[1] >= n else np.pad(lead, ((0, 0), (0, n - lead.shape[1])))
        _free_gpu()
    return lead.astype(np.float32)


def _demucs_model(name: str):
    from demucs.api import Separator as DemucsSeparator

    if name not in _demucs:
        _demucs[name] = DemucsSeparator(model=name, device=device(), shifts=1, overlap=0.25, progress=False)
    return _demucs[name]


def separate_vocals(y: np.ndarray, quality: str = "hq", progress: ProgressFn = None) -> tuple[np.ndarray, np.ndarray]:
    """Split a stereo mix (2, n) into (vocals, instrumental), both (2, n) float32.

    The instrumental is the exact residual ``mix - vocals`` so nothing is lost.
    """
    y = np.ascontiguousarray(y, dtype=np.float32)
    with _LOCK:
        if quality == "fast":
            sep = _demucs_model("htdemucs")
            import torch

            def cb(info):
                if progress and info.get("state") == "start":
                    progress(min(0.99, info["segment_offset"] / max(1, info["audio_length"])))

            sep.update_parameter(callback=cb)
            _, stems = sep.separate_tensor(torch.from_numpy(y), config.SR)
            voc = stems["vocals"].cpu().numpy().astype(np.float32)
        else:
            sep = _vocal_separator(VOCAL_MODEL_HQ)
            from audio_separator.separator.architectures import mdxc_separator

            with _tqdm_progress(mdxc_separator, progress, 0.0, 1.0):
                out = sep.separate_numpy(y.T, config.SR)
            key = next(k for k in out if "vocal" in k.lower())
            voc = np.asarray(out[key], dtype=np.float32).T
        n = y.shape[1]
        voc = voc[:, :n] if voc.shape[1] >= n else np.pad(voc, ((0, 0), (0, n - voc.shape[1])))
        inst = y - voc  # exact residual: vocals + instrumental == original mix
        _free_gpu()
    return voc.astype(np.float32), inst.astype(np.float32)


def separate_drums(y: np.ndarray, progress: ProgressFn = None) -> dict[str, np.ndarray]:
    """Demucs htdemucs_ft -> dict(drums, bass, other, vocals), each (2, n)."""
    import torch

    y = np.ascontiguousarray(y, dtype=np.float32)
    with _LOCK:
        sep = _demucs_model("htdemucs_ft")

        def cb(info):
            if progress and info.get("state") == "start":
                models = max(1, info.get("models", 1))
                frac = (info.get("model_idx_in_bag", 0) + info["segment_offset"] / max(1, info["audio_length"])) / models
                progress(min(0.99, frac))

        sep.update_parameter(callback=cb)
        _, stems = sep.separate_tensor(torch.from_numpy(y), config.SR)
        out = {k: v.cpu().numpy().astype(np.float32) for k, v in stems.items()}
        _free_gpu()
    return out


def separate_percussion(y: np.ndarray, progress: ProgressFn = None) -> np.ndarray:
    """Percussion stem (darbuka, riq, drums, claps…) of ``y`` (2, n) with Demucs htdemucs.

    Run on the instrumental: it tells where the original song's rhythm plays and where it stops."""
    import torch

    y = np.ascontiguousarray(y, dtype=np.float32)
    with _LOCK:
        sep = _demucs_model("htdemucs")

        def cb(info):
            if progress and info.get("state") == "start":
                progress(min(0.99, info["segment_offset"] / max(1, info["audio_length"])))

        sep.update_parameter(callback=cb)
        _, stems = sep.separate_tensor(torch.from_numpy(y), config.SR)
        drums = stems["drums"].cpu().numpy().astype(np.float32)
        _free_gpu()
    n = y.shape[1]
    return drums[:, :n] if drums.shape[1] >= n else np.pad(drums, ((0, 0), (0, n - drums.shape[1])))


def residual_music_db(vocals: np.ndarray) -> float:
    """How much non-vocal energy is left in the vocal stem (dB, lower = cleaner).

    Runs the vocal model a second time on the vocal stem and measures what it rejects.
    """
    v2, rest = separate_vocals(vocals, quality="hq")
    e_rest = float(np.mean(rest**2)) + 1e-12
    e_voc = float(np.mean(vocals**2)) + 1e-12
    return 10.0 * np.log10(e_rest / e_voc)


def _free_gpu():
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:  # pragma: no cover
        pass
