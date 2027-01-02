"""Download every AI model once, so the first song starts at once (the installer runs this).

    python -m app.prefetch
"""
from __future__ import annotations

import sys
import time

from . import config


def main() -> int:
    from . import analysis, separation

    print(f"device: {config.torch_device()}", flush=True)
    steps = [
        ("beat model", analysis._beat_this),
        ("vocals model", lambda: separation._vocal_separator(separation.VOCAL_MODEL_HQ)),
        ("lead / group model", separation._lead_separator),
        ("drums model", lambda: separation._demucs_model("htdemucs_ft")),
        ("fast model", lambda: separation._demucs_model("htdemucs")),
    ]
    for name, load in steps:
        t = time.time()
        print(f"loading {name} ...", flush=True)
        load()
        print(f"{name} ready ({time.time() - t:.0f} s)", flush=True)
    print("all models ready", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
