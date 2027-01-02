"""Download audio from a link (YouTube and other sites supported by yt-dlp) — local, personal use."""
from __future__ import annotations

import logging
import os
import shutil
import sys
import time
from pathlib import Path

from . import config

log = logging.getLogger("daf.download")

# yt-dlp needs a JavaScript runtime (Deno) for YouTube; it is installed in the venv's Scripts folder.
_scripts = str(Path(sys.executable).parent)
if _scripts not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _scripts + os.pathsep + os.environ.get("PATH", "")

ATTEMPTS = 3            # the first try and two more
WAITS = (3.0, 8.0)      # seconds before the 2nd and the 3rd try

# refusals that usually pass on another try (a fresh link from the site, a short network hiccup)
_TRANSIENT = (
    "http error 403", "forbidden", "http error 429", "too many requests", "http error 500", "http error 502",
    "http error 503", "http error 504", "unable to download video data", "unable to download webpage",
    "timed out", "timeout", "connection reset", "connection aborted", "remote end closed", "incompleteread",
    "incomplete read", "temporary failure", "giving up after", "did not get any data",
)
# ... except when the site said something that another try will not change
_FINAL = (
    "private video", "video is private", "video unavailable", "sign in", "members", "country", "max-filesize",
    "unsupported url", "http error 404", "live event", "premiere",
)

# what the site shows for the usual failures (in Arabic); the full English error goes to the log only
_MESSAGES = (
    (("private video", "video is private"), "المقطع خاص، فما نقدر ننزّله."),
    (("sign in to confirm your age", "age-restricted", "age restricted", "inappropriate for some users"),
     "المقطع مقيّد بالعمر ويحتاج تسجيل دخول، فما نقدر ننزّله. الحل: رفع ملف الأغنية نفسه."),
    (("not a bot",),
     "الموقع طلب تأكيد إن الطلب مو من برنامج آلي. الحل: المحاولة بعد شوي، أو رفع ملف الأغنية نفسه."),
    (("members-only", "members only", "join this channel"), "المقطع للمشتركين بس، فما نقدر ننزّله."),
    (("not available in your country", "geo restrict", "geo-restrict", "blocked it in your country"),
     "المقطع مو متاح في بلدك."),
    (("live event", "this live", "is live", "premiere", "is not yet available"),
     "هذا بث مباشر أو عرض لسه ما بدأ، فما ينفع ينزل."),
    (("video unavailable", "has been removed", "no longer available", "been terminated", "not available",
      "does not exist", "http error 404"),
     "المقطع غير متاح: محذوف أو مقفل، أو الرابط فيه غلط."),
    (("unsupported url", "no video formats", "no suitable formats", "is not a valid url"),
     "ما لقينا أغنية في هذا الرابط. الحل: رابط صفحة الأغنية نفسها، أو رفع ملف الأغنية."),
    (("larger than max-filesize", "file is larger"), "الملف أكبر من 2 جيجا."),
    (("getaddrinfo", "failed to resolve", "name or service not known", "nodename nor servname",
      "network is unreachable", "no route to host", "connection refused"),
     "ما فيه اتصال بالإنترنت. الحل: التأكد من الاتصال والمحاولة مرة ثانية."),
    (("http error 403", "forbidden", "http error 429", "too many requests"),
     "الموقع رفض التحميل 3 مرات ورا بعض. الحل: المحاولة بعد دقائق، أو رفع ملف الأغنية نفسه."),
    (("timed out", "timeout", "connection reset", "connection aborted", "remote end closed", "incomplete"),
     "الاتصال انقطع وقت التحميل 3 مرات. الحل: المحاولة بعد شوي."),
)
FALLBACK = "ما قدرنا ننزّل الأغنية من الرابط. الحل: المحاولة بعد شوي، أو رفع ملف الأغنية نفسه."


class DownloadFailed(RuntimeError):
    """A failed download, with a short Arabic message for the site."""


def arabic_message(err: str) -> str:
    low = err.lower()
    for keys, msg in _MESSAGES:
        if any(k in low for k in keys):
            return msg
    return FALLBACK


def is_transient(err: str) -> bool:
    low = err.lower()
    return any(k in low for k in _TRANSIENT) and not any(k in low for k in _FINAL)


def _forget(dst_dir: Path) -> None:
    """Before another try: drop the half-downloaded file and what yt-dlp remembers about the site."""
    for p in dst_dir.glob("download.*"):
        try:
            p.unlink()
        except OSError:
            pass
    shutil.rmtree(config.CACHE_DIR / "yt-dlp", ignore_errors=True)


def download(url: str, dst_dir: Path, progress=None, on_retry=None, on_length=None) -> tuple[Path, str]:
    """``on_retry(n, total)`` is called before try number n (2, 3…) when the site refused the download.
    ``on_length(seconds)``: the song's length, as soon as the site tells it (for the time left)."""
    import yt_dlp

    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("الرابط لازم يبدأ بـ http أو https")
    dst_dir.mkdir(parents=True, exist_ok=True)

    told = []

    def hook(d):
        if on_length and not told and (d.get("info_dict") or {}).get("duration"):
            told.append(True)
            try:
                on_length(float(d["info_dict"]["duration"]))
            except (TypeError, ValueError):
                pass
        if progress and d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                progress(min(0.99, d.get("downloaded_bytes", 0) / total))

    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(dst_dir / "download.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "cachedir": str(config.CACHE_DIR / "yt-dlp"),
        "progress_hooks": [hook],
        "max_filesize": 2 * 1024**3,
        "retries": 5,
        "fragment_retries": 5,
        "extractor_retries": 2,
        "socket_timeout": 30,
    }
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                path = Path(ydl.prepare_filename(info))
            break
        except Exception as e:  # noqa: BLE001 - yt-dlp and network errors
            err = str(e)
            if attempt < ATTEMPTS and is_transient(err):
                log.warning("download refused (try %d of %d), trying again: %s", attempt, ATTEMPTS, err)
                _forget(dst_dir)
                if on_retry:
                    on_retry(attempt + 1, ATTEMPTS)
                time.sleep(WAITS[attempt - 1])
                continue
            log.error("download failed (try %d of %d): %s", attempt, ATTEMPTS, err)
            raise DownloadFailed(arabic_message(err)) from e
    if not path.exists():
        cands = sorted(p for p in dst_dir.glob("download.*") if not p.name.endswith((".part", ".ytdl")))
        if not cands:
            raise DownloadFailed(FALLBACK)
        path = cands[0]
    return path, info.get("title") or "من الرابط"
