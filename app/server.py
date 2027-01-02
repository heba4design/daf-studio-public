"""Daf Studio web server (FastAPI). Run:  python -m app.server"""
from __future__ import annotations

import json
import logging
import re
import sys
import threading
import webbrowser
from pathlib import Path

from . import config  # noqa: F401  (sets model cache folders first)

import uvicorn  # noqa: E402
from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from . import arranger, audio_io, jobs, library, pipeline, renderer  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.FileHandler(config.LOGS_DIR / "server.log", encoding="utf-8"), logging.StreamHandler(sys.stdout)],
)
for noisy in ("audio_separator", "httpx", "numba", "urllib3", "matplotlib"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("daf.server")

app = FastAPI(title="استوديو الدف")
manager = jobs.JobManager()
STATE = {"models": "loading", "gpu": None}

ALLOWED_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".webm", ".mp4", ".mov", ".mkv", ".avi", ".wma", ".3gp"}
FILE_WHITELIST = re.compile(r"^(peaks_src\.json|voice\.flac|lead_voice\.flac|render/(vocals|lead|back|daf|claps)\.flac|"
                            r"render/(mix\.(mp3|wav)|peaks\.json|video\.mp4|final\.(mp3|wav))|render/trial/(daf|claps)\.flac|lyrics\.json)$")


def _preload() -> None:
    try:
        import torch

        STATE["gpu"] = torch.cuda.get_device_name(0) if config.torch_device() == "cuda" else None
        from . import analysis, separation

        with separation._LOCK:
            separation._vocal_separator(separation.VOCAL_MODEL_HQ)
        analysis._beat_this()
        STATE["models"] = "ready"
        log.info("models ready (gpu=%s)", STATE["gpu"])
    except Exception as e:  # noqa: BLE001
        STATE["models"] = f"error: {e}"
        log.exception("model preload failed")


# ----------------------------------------------------------------------------- pages
@app.get("/")
def index():
    """The page, with the script and style versioned by their file time (updates show at once)."""
    from fastapi.responses import HTMLResponse

    html = (config.WEB_DIR / "index.html").read_text(encoding="utf-8")
    for name in ("i18n.js", "app.js", "style.css"):
        v = int((config.WEB_DIR / name).stat().st_mtime)
        html = html.replace(f"/static/{name}", f"/static/{name}?v={v}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=config.WEB_DIR), name="static")
config.LIBRARY_DIR.mkdir(exist_ok=True)
# only the daf / clap recordings and loops are served: library.json and songs.json (song titles, links) stay private
app.mount("/library/kits", StaticFiles(directory=config.LIBRARY_DIR / "kits"), name="library-kits")
if (config.LIBRARY_DIR / "claps").is_dir():
    app.mount("/library/claps", StaticFiles(directory=config.LIBRARY_DIR / "claps"), name="library-claps")
if (config.LIBRARY_DIR / "loops").is_dir():  # the public download has no recorded loops, only single strokes
    app.mount("/library/loops", StaticFiles(directory=config.LIBRARY_DIR / "loops"), name="library-loops")


# ----------------------------------------------------------------------------- api
@app.get("/api/status")
def status():
    lib = library.load()
    return {
        "models": STATE["models"], "gpu": STATE["gpu"],
        "library": {"families": len(lib.get("families", [])), "kits": len(lib.get("kits", [])),
                    "builtin": len(lib.get("builtin", []))},
        "queue": manager.q.qsize(),
        # a song (or a voice check) is being worked on or waits: the program asks before closing
        "busy": manager.current is not None or any(
            j.get("status") in ("queued", "running") or j.get("voices_check") in ("queued", "running")
            or j.get("lyrics") in ("queued", "running")
            for j in list(manager.jobs.values())),
    }


@app.get("/api/library")
def get_library():
    lib = library.load()
    return JSONResponse({**library.public(lib), "default_kit": library.default_kit(lib)})


@app.get("/api/defaults")
def defaults():
    return {"settings": arranger.DEFAULTS, "levels": arranger.LEVEL_NAMES, "steps": jobs.STEP_NAMES}


def _job_view(job: dict, full: bool = False) -> dict:
    v = dict(job)
    v["queue_position"] = manager.queue_position(job["id"]) if job["status"] == "queued" else 0
    # seconds until it is ready, at this computer's own pace (and the songs before it in the queue)
    v["eta"] = manager.eta(job["id"]) if job["status"] in ("queued", "running") else None
    if job.get("voices_check") in ("queued", "running"):
        v["voices_eta"] = manager.eta(job["id"], voices=True)
    if not full:
        return v
    d = config.JOBS_DIR / job["id"]
    an_p, res_p = d / "analysis.json", d / "render" / "result.json"
    if an_p.exists():
        an = json.loads(an_p.read_text(encoding="utf-8"))
        v["analysis"] = {k: an.get(k) for k in ("duration", "bpm", "meter", "feel", "character", "character_score",
                                                  "syllable_rate", "leak_db", "acapella", "gaps", "curves", "beat_method")}
        v["analysis"]["orig_perc"] = bool(an.get("orig_perc"))
        for k in ("song_start", "song_end", "edge_lead", "edge_tail", "half_time", "compound", "meter_hint", "voices"):
            v["analysis"][k] = an.get(k)
        if an.get("orig_perc"):
            runs = []  # [t0, t1, state]: where the original's percussion plays (2), plays lightly (1) or rests (0)
            for b in an["bars"]:
                t0, t1, st = max(0.0, b["t0"]), min(an["duration"], b["t1"]), b.get("perc_state", 2)
                if t1 <= t0:
                    continue
                if runs and runs[-1][2] == st:
                    runs[-1][1] = round(t1, 3)
                else:
                    runs.append([round(t0, 3), round(t1, 3), st])
            v["analysis"]["perc_runs"] = runs
    if res_p.exists():
        v["result"] = json.loads(res_p.read_text(encoding="utf-8"))
        # one slot in the mixer for each voice: two only when the song has a group beside the lead
        v["result"]["two_voices"] = bool(v["result"].get("voices")) and an_p.exists() and arranger.two_voices(an)
    meta_p = d / "meta.json"
    if meta_p.exists():
        v["meta"] = json.loads(meta_p.read_text(encoding="utf-8"))
    return v


@app.get("/api/jobs")
def list_jobs():
    return [_job_view(j) for j in manager.list()]


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    return _job_view(job, full=True)


@app.post("/api/jobs")
async def create_job(file: UploadFile | None = File(None), url: str = Form(""), settings: str = Form("{}"),
                     quality: str = Form("hq"), double_pass: bool = Form(False), mark_first: bool = Form(False)):
    try:
        st = json.loads(settings or "{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "إعدادات غير صالحة")
    if file is None and not url.strip():
        raise HTTPException(400, "اختر ملف أو حط رابط")
    jid, d = manager.reserve()
    src = None
    name = "من الرابط"
    if file is not None:
        ext = Path(file.filename or "").suffix.lower()
        if ext not in ALLOWED_EXT:
            raise HTTPException(400, f"صيغة الملف غير مدعومة ({ext or 'بدون امتداد'})")
        src = d / f"upload{ext}"
        with open(src, "wb") as fh:
            while chunk := await file.read(1024 * 1024):
                fh.write(chunk)
        name = Path(file.filename).stem[:120]
    job = manager.create(name, st, src_path=src, url=url.strip() or None,
                         quality="fast" if quality == "fast" else "hq", double_pass=bool(double_pass), jid=jid,
                         mark_first=bool(mark_first))
    return _job_view(job)


@app.post("/api/jobs/{jid}/render")
def rerender(jid: str, payload: dict = Body(...)):
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    if job["status"] in ("queued", "running"):
        raise HTTPException(409, "العمل قيد المعالجة، انتظر شوي")
    st = dict(job.get("settings") or {})
    st.update(payload.get("settings") or {})
    d = config.JOBS_DIR / jid
    if (d / "analysis.json").exists():
        try:  # a quick check before the queue: the marks and the removed words must leave some of the song
            pv = pipeline.plan_preview(d, st)
            st["marks"], st["words"] = pv["marks"], pv["words"]
        except ValueError as e:
            raise HTTPException(400, str(e))
    return _job_view(manager.rerender(jid, st, payload.get("gains")))


@app.post("/api/jobs/{jid}/plan")
def plan_preview(jid: str, payload: dict = Body(...)):
    """What the daf would do with these settings and marks, drawn on the page while the user marks
    (no sound is made, so it is instant)."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    d = config.JOBS_DIR / jid
    if not (d / "analysis.json").exists():
        raise HTTPException(409, "الأغنية لسه ما تحلّلت")
    st = dict(job.get("settings") or {})
    st.update(payload.get("settings") or {})
    try:
        return pipeline.plan_preview(d, st)
    except ValueError as e:
        raise HTTPException(400, str(e))


_trial_lock = threading.Lock()


@app.post("/api/jobs/{jid}/trial")
def trial(jid: str, payload: dict = Body(...)):
    """Another daf (sound and/or rhythm) tried on the finished song, beside the current one."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    d = config.JOBS_DIR / jid
    if job.get("status") != "done" or not (d / "render" / "result.json").exists():
        raise HTTPException(409, "الأغنية لسه ما خلصت")
    lib = library.load()
    kit, fam = str(payload.get("kit") or ""), str(payload.get("family") or "")
    if kit and not library.kit_meta(lib, kit):
        raise HTTPException(400, "صوت الدف هذا مو موجود")
    if fam and not library.family(lib, fam):
        raise HTTPException(400, "الإيقاع هذا مو موجود")
    with _trial_lock:
        try:
            return pipeline.render_trial(d, kit, fam)
        except Exception as e:  # noqa: BLE001
            log.exception("trial failed")
            raise HTTPException(500, "ما قدرت أجهّز التجربة") from e


@app.post("/api/jobs/{jid}/lyrics")
def start_lyrics(jid: str, again: bool = False):
    """Write the words of the song, each with its time (in the background: the song stays ready)."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    if not (config.JOBS_DIR / jid / "analysis.json").exists():
        raise HTTPException(409, "الأغنية لسه ما تحلّلت")
    return _job_view(manager.request_lyrics(jid, again=again))


@app.post("/api/jobs/{jid}/lyrics/word")
def fix_lyrics_word(jid: str, payload: dict = Body(...)):
    """A word of the song corrected by hand (empty: taken away)."""
    from . import lyrics

    if not manager.get(jid):
        raise HTTPException(404, "العمل غير موجود")
    try:
        return lyrics.set_word(config.JOBS_DIR / jid, int(payload.get("i", -1)), str(payload.get("text") or ""))
    except (TypeError, ValueError) as e:
        raise HTTPException(400, str(e) or "الكلمة غير موجودة")


@app.post("/api/jobs/{jid}/suggest")
def suggest(jid: str, payload: dict | None = Body(None)):
    """A daf that suits the song, after the current one and those already tried (instant)."""
    job = manager.get(jid)
    d = config.JOBS_DIR / jid
    if not job or not (d / "render" / "result.json").exists():
        raise HTTPException(404, "العمل غير موجود")
    tried = (payload or {}).get("tried") or []
    return {"suggestion": pipeline.suggest_daf(d, tried if isinstance(tried, list) else [])}


@app.post("/api/jobs/{jid}/word")
def refine_word(jid: str, payload: dict = Body(...)):
    """A word the user selected in the editor: where the cut goes (its edges on the quietest moment
    nearby, on the beat when possible) and the crossfade of the join. Instant; nothing is saved."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    d = config.JOBS_DIR / jid
    if not (d / "analysis.json").exists():
        raise HTTPException(409, "الأغنية لسه ما تحلّلت")
    try:
        a, b = float(payload["t0"]), float(payload["t1"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "التحديد غير صحيح")
    if not (b - a >= 0.03):
        raise HTTPException(400, "التحديد قصير جداً")
    return pipeline.refine_word(d, a, b, str(payload.get("soft") or "auto"))


@app.post("/api/jobs/{jid}/editor")
def editor_files(jid: str):
    """What the editor needs (the voice in the song's own time, the beats), made once."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    d = config.JOBS_DIR / jid
    if not (d / "analysis.json").exists():
        raise HTTPException(409, "الأغنية لسه ما تحلّلت")
    return pipeline.editor_files(d, gate=(job.get("settings") or {}).get("gate", True) is not False)


@app.post("/api/jobs/{jid}/mizmar")
def find_mizmar(jid: str):
    """Places where a mizmar (a loud instrument) seems left in the voice: suggestions for the editor."""
    from . import mizmar

    job = manager.get(jid)
    d = config.JOBS_DIR / jid
    if not job or not (d / "instrumental_src.flac").exists():
        raise HTTPException(404, "العمل غير موجود")
    try:
        return {"places": mizmar.find(d)}
    except Exception as e:  # noqa: BLE001 - only suggestions
        log.warning("mizmar %s failed: %s", jid, e)
        return {"places": []}


@app.post("/api/jobs/{jid}/reanalyze")
def reanalyze(jid: str, background: bool = False, payload: dict | None = Body(None)):
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    if job["status"] in ("queued", "running"):
        raise HTTPException(409, "العمل قيد المعالجة، انتظر شوي")
    settings = (payload or {}).get("settings") if isinstance(payload, dict) else None
    return _job_view(manager.reanalyze(jid, background=background, settings=settings))


@app.post("/api/jobs/{jid}/voices")
def check_voices(jid: str):
    """Look for the lead singer and his group in a song made before they were apart (by itself, in
    the background: the song stays ready)."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    return _job_view(manager.check_voices(jid))


@app.post("/api/jobs/{jid}/mix")
def mix(jid: str, payload: dict = Body(...)):
    """Final master with the user's fader values (dB)."""
    job = manager.get(jid)
    if not job:
        raise HTTPException(404, "العمل غير موجود")
    rd = config.JOBS_DIR / jid / "render"
    gains = {k: float(v) for k, v in (payload.get("gains") or {}).items() if k in ("vocals", "lead", "back", "daf", "claps")}
    fmt = "wav" if payload.get("format") == "wav" else "mp3"
    stems = [audio_io.load(rd / f"{n}.flac") for n in ("vocals", "daf", "claps")]
    parts = {}
    if (rd / "lead.flac").exists() and (rd / "back.flac").exists():  # the lead singer and his group apart
        parts = {"lead": audio_io.load(rd / "lead.flac"), "back": audio_io.load(rd / "back.flac")}
    out = renderer.master(*stems, gains_db=gains, **parts)
    audio_io.save(rd / "final.wav", out, subtype="PCM_16")
    if fmt == "mp3":
        audio_io.encode_mp3(rd / "final.wav", rd / "final.mp3")
    return {"file": f"render/final.{fmt}"}


@app.post("/api/jobs/{jid}/video")
def make_video(jid: str):
    job = manager.get(jid)
    if not job or not job.get("has_video"):
        raise HTTPException(400, "هذا العمل ما فيه فيديو")
    return _job_view(manager.video(jid))


@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    job = manager.get(jid)
    if job and job["status"] == "running":
        raise HTTPException(409, "ما يمديك تحذفه وهو قيد المعالجة")
    manager.delete(jid)
    return {"ok": True}


@app.get("/api/jobs/{jid}/file/{path:path}")
def job_file(jid: str, path: str, download: str | None = None):
    if not FILE_WHITELIST.match(path):
        raise HTTPException(404)
    job = manager.get(jid)
    if not job:
        raise HTTPException(404)
    f = (config.JOBS_DIR / jid / path).resolve()
    if not f.is_file() or config.JOBS_DIR.resolve() not in f.parents:
        raise HTTPException(404)
    headers = {"Cache-Control": "no-store"}
    if download:
        return FileResponse(f, filename=download, headers=headers)
    return FileResponse(f, headers=headers)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    port = config.PORT
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    else:
        running = _running_url()
        if running:  # opened twice: show the one already running instead of a second copy
            print(f"\n  Daf Studio is already running: {running}\n", flush=True)
            if "--no-browser" not in sys.argv:
                webbrowser.open(running)
            return
    port = _free_port(config.HOST, port)
    threading.Thread(target=_preload, daemon=True).start()
    url = f"http://{config.HOST}:{port}"
    try:
        RUNNING_FILE.write_text(json.dumps({"url": url}), encoding="utf-8")
    except OSError:
        pass
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"\n  استوديو الدف شغّال على: {url}\n  (لإيقافه: أغلق هذي النافذة)\n"
          f"\n  Daf Studio is running at: {url}\n  (close this window to stop it)\n", flush=True)
    uvicorn.run(app, host=config.HOST, port=port, log_level="warning")


RUNNING_FILE = config.DATA_DIR / "running.json"


def _running_url() -> str | None:
    """The address of a Daf Studio that already runs on this data folder, if it answers."""
    import urllib.request

    try:
        url = json.loads(RUNNING_FILE.read_text(encoding="utf-8"))["url"]
        with urllib.request.urlopen(url + "/api/status", timeout=1.5) as r:
            return url if "models" in json.loads(r.read().decode("utf-8")) else None
    except Exception:  # noqa: BLE001
        return None


def _free_port(host: str, start: int) -> int:
    """The configured port, or the next free one (another program may already use it)."""
    import socket

    for p in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, p))
                return p
            except OSError:
                continue
    return start


if __name__ == "__main__":
    main()
