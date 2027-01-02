"""Background job queue: one GPU worker processes songs; state is saved on disk.

The graphics card handles one song at a time, so jobs wait in a queue. What the user asks for
(a new song, a new arrangement, a video) always goes before background updates of old songs, and
a queue cut short by closing the program picks up again at the next start."""
from __future__ import annotations

import json
import logging
import itertools
import queue
import shutil
import statistics
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import audio_io, config, pipeline

log = logging.getLogger("daf.jobs")

STEP_NAMES = {
    "queued": "في الانتظار", "download": "تنزيل من الرابط", "decode": "قراءة الملف", "separate": "فصل الصوت عن الموسيقى",
    "clean": "تنظيف مضاعف للصوت", "voices": "فصل المنشد عن الفرقة", "analyze": "تحليل الإيقاع والسكتات", "arrange": "توزيع الدف", "render": "عزف الدف والتصفيق",
    "export": "المكساج والتصدير", "video": "تجهيز الفيديو", "done": "جاهز", "error": "صار خطأ",
    "marks": "بانتظار تحديدك للسكتات والقص",
}

# ------------------------------------------------------------------ time left
# Seconds of work for each second of song, step by step. Each computer learns its own from the songs
# it has done (the median of the last ones); these starting values (measured on a graphics card like
# the one the site was made on) count only until the first song is done there.
RATE0 = {"download": 0.03, "decode": 0.003, "separate": 0.05, "clean": 0.05, "voices": 0.13,
         "analyze": 0.05, "arrange": 0.002, "render": 0.01, "export": 0.027, "video": 0.15}
ORDER = ["download", "decode", "separate", "clean", "voices", "analyze", "arrange", "render", "export", "video"]
# where the long steps sit on the progress bar (pipeline.prepare and the download): how far into one a song is
SPAN = {"download": (0.0, 0.02), "separate": (0.03, 0.47), "voices": (0.5, 0.56), "analyze": (0.56, 0.75)}
HEAVY = {"separate", "clean", "voices", "analyze"}  # the graphics card's work: a slower card slows all of them


def _length(path: Path) -> float | None:
    """The song's length before it is processed (only the time left needs it)."""
    try:
        return round(float(audio_io.probe(path)["duration"]), 2) or None
    except Exception:  # noqa: BLE001
        return None


class JobManager:
    def __init__(self) -> None:
        self.jobs: dict[str, dict] = {}
        self.q: queue.PriorityQueue = queue.PriorityQueue()
        self._seq = itertools.count()
        self.lock = threading.RLock()
        self.current: tuple[str, str, float] | None = None  # (kind, job id, started) of what the worker runs now
        self._load()
        self.worker = threading.Thread(target=self._loop, name="daf-worker", daemon=True)
        self.worker.start()

    # ------------------------------------------------------------------ persistence
    def _dir(self, jid: str) -> Path:
        return config.JOBS_DIR / jid

    def _save(self, job: dict) -> None:
        d = self._dir(job["id"])
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / "job.json.tmp"
        tmp.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        tmp.replace(d / "job.json")

    def _load(self) -> None:
        for p in config.JOBS_DIR.glob("*/job.json"):
            try:
                job = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if job.get("voices_check") in ("queued", "running"):
                job.pop("voices_check")
            if job.get("lyrics") in ("queued", "running"):  # stopped with the program: asked again from the page
                for k in ("lyrics", "lyrics_progress", "lyrics_note"):
                    job.pop(k, None)
            self.jobs[job["id"]] = job
        # resume what was waiting or running when the program closed (oldest first)
        for job in sorted(self.jobs.values(), key=lambda j: j.get("created", 0)):
            if job.get("status") not in ("queued", "running"):
                continue
            pend = job.get("pending") or {}
            kind = pend.get("kind") or ("video" if job.get("step") == "video"
                                        else "full" if job.get("status") == "running"  # cut mid-way: redo it all (cached)
                                        else "render" if abs(float(job.get("progress") or 0) - 0.75) < 1e-6 else "full")
            prio = pend.get("prio", 1 if (job.get("result") or job.get("finished")) else 0)  # done before = an update
            job.update(status="queued", step="video" if kind == "video" else "queued", message="")
            job["step_name"] = STEP_NAMES[job["step"]]
            self._enqueue(kind, job["id"], prio, save=True)

    def _enqueue(self, kind: str, jid: str, prio: int = 0, save: bool = False) -> None:
        """prio 0 = asked by the user (runs first), 1 = background update."""
        job = self.jobs.get(jid)
        if job is not None:
            job["pending"] = {"kind": kind, "prio": prio}
            if save:
                self._save(job)
        self.q.put((prio, next(self._seq), (kind, jid, {})))

    # ------------------------------------------------------------------ public api
    def list(self) -> list[dict]:
        with self.lock:
            return sorted(self.jobs.values(), key=lambda j: -j["created"])

    def get(self, jid: str) -> dict | None:
        with self.lock:
            return self.jobs.get(jid)

    def reserve(self) -> tuple[str, Path]:
        jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        d = self._dir(jid)
        d.mkdir(parents=True, exist_ok=True)
        return jid, d

    def create(self, name: str, settings: dict, src_path: Path | None = None, url: str | None = None,
               quality: str = "hq", double_pass: bool = False, jid: str | None = None,
               mark_first: bool = False) -> dict:
        jid = jid or self.reserve()[0]
        d = self._dir(jid)
        d.mkdir(parents=True, exist_ok=True)
        job = {
            "id": jid, "name": name, "created": time.time(), "status": "queued", "step": "queued",
            "step_name": STEP_NAMES["queued"], "progress": 0.0, "message": "", "settings": settings,
            "quality": quality, "double_pass": double_pass, "url": url, "src": None, "has_video": False,
            "version": 0, "gains": {},
        }
        if mark_first:
            job["mark_first"] = True  # stop after the analysis: the user marks silences and cuts, then the daf
        if src_path is not None:
            job["src"] = src_path.name
            job["duration"] = _length(src_path)
        with self.lock:
            self.jobs[jid] = job
            self._enqueue("full", jid, 0, save=True)
        return job

    def rerender(self, jid: str, settings: dict, gains: dict | None = None) -> dict:
        job = self.get(jid)
        if not job:
            raise KeyError(jid)
        with self.lock:
            job.update(status="queued", step="queued", step_name=STEP_NAMES["queued"], progress=0.75,
                       settings=settings, message="")
            if gains is not None:
                job["gains"] = gains
            self._enqueue("render", jid, 0, save=True)
        return job

    def reanalyze(self, jid: str, background: bool = False, settings: dict | None = None) -> dict:
        """Run the analysis and the arrangement again with the current engine (separation is kept).

        ``background``: an update of an old song, done only when nobody is waiting."""
        job = self.get(jid)
        if not job:
            raise KeyError(jid)
        (self._dir(jid) / "analysis.json").unlink(missing_ok=True)
        with self.lock:
            st = dict(job.get("settings") or {})
            st.update({k: v for k, v in (settings or {}).items() if k not in ("overrides", "marks")})
            st.pop("overrides", None)  # sections change with a new analysis
            st.pop("beat_shift", None)
            job.update(status="queued", step="queued", step_name=STEP_NAMES["queued"], progress=0.55,
                       settings=st, message="")
            self._enqueue("full", jid, 1 if background else 0, save=True)
        return job

    def check_voices(self, jid: str) -> dict:
        """Look for the lead singer and his group in a song made before they were apart (it runs by
        itself when the song opens). The song stays ready and playable all the while: only
        ``voices_check`` changes (queued, running, done or failed)."""
        job = self.get(jid)
        if not job:
            raise KeyError(jid)
        with self.lock:
            vc = job.get("voices_check")
            retry = vc == "failed" and time.time() - float(job.get("voices_failed_at") or 0) > 600  # e.g. a model still downloading
            if job.get("status") == "done" and (vc is None or retry):
                job["voices_check"] = "queued"
                self._save(job)
                self.q.put((1, next(self._seq), ("voices", jid, {})))
        return job

    def request_lyrics(self, jid: str, again: bool = False) -> dict:
        """Write the words of a finished song (by itself, in the background: the song stays ready).
        ``lyrics`` changes: queued, running (with ``lyrics_progress``), done or failed."""
        job = self.get(jid)
        if not job:
            raise KeyError(jid)
        with self.lock:
            if job.get("lyrics") not in ("queued", "running") and (again or job.get("lyrics") != "done"):
                job.update(lyrics="queued", lyrics_progress=0.0, lyrics_note="")
                self._save(job)
                self.q.put((0, next(self._seq), ("lyrics", jid, {})))
        return job

    def _lyrics(self, job: dict) -> None:
        from . import lyrics

        jid = job["id"]
        with self.lock:
            if job.get("lyrics") != "queued":
                return
            job["lyrics"] = "running"
            self._save(job)
        last = {"t": 0.0}

        def prog(frac: float, note: str | None = None) -> None:
            job["lyrics_progress"] = round(float(frac), 3)
            if note is not None:
                job["lyrics_note"] = note
            if time.time() - last["t"] > 1.0:
                last["t"] = time.time()
                with self.lock:
                    self._save(job)

        try:
            data = lyrics.transcribe(self._dir(jid), progress=prog)
            with self.lock:
                job.update(lyrics="done", lyrics_progress=1.0, lyrics_note="", lyrics_words=len(data["words"]))
                self._save(job)
        except Exception as e:  # noqa: BLE001 - the song stays as it was
            log.error("lyrics %s failed: %s\n%s", jid, e, traceback.format_exc())
            with self.lock:
                job.update(lyrics="failed", lyrics_note=str(e)[:200])
                self._save(job)

    def _voices(self, job: dict) -> None:
        jid = job["id"]
        with self.lock:
            if job.get("voices_check") != "queued":
                return
            job["voices_check"] = "running"
            self._save(job)
        try:
            found = pipeline.add_voices(self._dir(jid))
            with self.lock:
                job["voices_check"] = "done"
                job["voices_two"] = bool(found.get("two"))
                job["version"] = job.get("version", 0) + 1
                self._save(job)
        except Exception as e:  # noqa: BLE001 - the song stays as it was, with one voice
            log.error("voices check %s failed: %s\n%s", jid, e, traceback.format_exc())
            with self.lock:
                job["voices_check"] = "failed"
                job["voices_failed_at"] = time.time()
                self._save(job)

    # ------------------------------------------------------------------ time left
    def _rates(self) -> tuple[dict[str, float], set[str]]:
        """Seconds of work per second of song for each step on this computer: the median of the last
        songs done here (RATE0 until there is one), and the steps it has seen. Called with the lock held."""
        seen: dict[str, list[tuple[float, float]]] = {}
        for j in self.jobs.values():
            dur = float(j.get("duration") or 0)
            if dur < 10:
                continue
            when = float(j.get("finished") or j.get("created") or 0)
            for s, sec in (j.get("step_times") or {}).items():
                if s in RATE0 and sec > 0:
                    seen.setdefault(s, []).append((when, sec / dur))
        rates = dict(RATE0)
        for s, xs in seen.items():
            last = [r for _, r in sorted(xs)[-9:]]
            if len(last) < 3:
                last.append(RATE0[s])  # with only one or two songs the starting value still counts
            rates[s] = statistics.median(last)
        return rates, set(seen)

    def _typical(self) -> float:
        """A song's usual length here: for the time left before a song's own length is known."""
        durs = [float(j["duration"]) for j in self.jobs.values() if j.get("duration")]
        return statistics.median(durs) if durs else 240.0

    def _plan(self, job: dict, kind: str) -> list[str]:
        """The steps a run of this kind goes through (the ones already saved are skipped, as the pipeline does)."""
        if kind in ("render", "video", "voices"):
            return {"render": ["arrange", "render", "export"], "video": ["video"], "voices": ["voices"]}[kind]
        d = self._dir(job["id"])
        s = []
        if job.get("url") and not job.get("src"):
            s.append("download")
        if not (d / "source.wav").exists():
            s.append("decode")
        if not (d / "vocals_src.flac").exists():
            s += ["separate", "clean"] if job.get("double_pass") else ["separate"]
        if job.get("quality") != "fast" and not (d / "lead_src.flac").exists():
            s.append("voices")
        if not (d / "analysis.json").exists():
            s.append("analyze")
        if job.get("mark_first") and not job.get("finished"):
            return s  # it stops there for the marking page
        return s + ["arrange", "render", "export"]

    def _cost(self, job: dict, steps: list[str], rates: dict, k: float = 1.0) -> float:
        dur = float(job.get("duration") or 0) or self._typical()
        return sum(max(0.4, rates.get(s, 0.01) * dur * (k if s in HEAVY else 1.0)) for s in steps)

    def _left_now(self, job: dict, kind: str, started: float, rates: dict, known: set) -> float:
        """Seconds left of the run the worker is on: the running step from how fast it really goes, then the
        steps after it. On a computer's very first song its pace also tells how fast the heavy steps after it
        will go (a computer without a graphics card is many times slower than the starting values)."""
        now = time.time()
        if kind == "lyrics":  # about a third of the song's length on a graphics card
            return max(2.0, 0.3 * float(job.get("duration") or self._typical()) - (now - started))
        if kind == "voices":
            return max(2.0, self._cost(job, ["voices"], rates) - (now - started))
        plan = self._plan(job, kind)
        step = job.get("step")
        if step not in ORDER:  # it has only just started
            return self._cost(job, plan, rates)
        rest = [s for s in plan if ORDER.index(s) > ORDER.index(step)]
        e = max(0.0, now - float(job.get("step_t0") or now))
        expect = self._cost(job, [step], rates)
        k, left = 1.0, None
        if step in SPAN:
            lo, hi = SPAN[step]
            f = min(1.0, (float(job.get("progress") or 0) - lo) / (hi - lo))
            if e >= 1.0 and f > 0.02:
                w = min(1.0, f / 0.5)  # the further into the step, the more its real pace counts
                whole = w * (e / f) + (1 - w) * max(expect, e)
                left = max(0.0, whole - e)
                r = whole / expect
                if step in HEAVY and step not in known and f >= 0.25 and (r >= 2.5 or r <= 0.4):
                    k = min(8.0, max(0.25, r))  # clearly another kind of computer, not one slow step
        if left is None:
            left = max(expect - e, 0.15 * expect)  # taking longer than usual: a little more
        return left + self._cost(job, rest, rates, k)

    def eta(self, jid: str, voices: bool = False) -> int | None:
        """Seconds until the song is ready (or until its marking page): what the worker is on now, the
        songs before it in the queue, then its own steps. ``voices``: the check for the lead and the group."""
        with self.lock:
            job = self.jobs.get(jid)
            if not job:
                return None
            if voices:
                if job.get("voices_check") not in ("queued", "running"):
                    return None
            elif job.get("status") not in ("queued", "running"):
                return None
            rates, known = self._rates()
            total = 0.0
            cur = self.current
            if cur and cur[1] in self.jobs:
                total += self._left_now(self.jobs[cur[1]], cur[0], cur[2], rates, known)
                if cur[1] == jid and (cur[0] == "voices") == voices:
                    return max(1, round(total))
            with self.q.mutex:
                items = sorted(self.q.queue, key=lambda it: (it[0], it[1]))
            seen = set()
            for _, _, (kind, qid, _) in items:
                q = self.jobs.get(qid)
                key = (qid, kind == "voices")
                if q is None or key in seen or (cur and cur[1] == qid and (cur[0] == "voices") == key[1]):
                    continue
                if kind == "voices" and q.get("voices_check") != "queued":
                    continue  # a check that already ran
                if kind != "voices" and q.get("status") != "queued":
                    continue  # a song queued twice: the worker skips the second one
                seen.add(key)
                total += self._cost(q, self._plan(q, kind), rates)
                if qid == jid and key[1] == voices:
                    return max(1, round(total))
            return None

    def video(self, jid: str) -> dict:
        job = self.get(jid)
        if not job:
            raise KeyError(jid)
        with self.lock:
            job.update(status="queued", step="video", step_name=STEP_NAMES["video"], message="")
            self._enqueue("video", jid, 0, save=True)
        return job

    def delete(self, jid: str) -> None:
        with self.lock:
            job = self.jobs.pop(jid, None)
        if job:
            shutil.rmtree(self._dir(jid), ignore_errors=True)

    def queue_position(self, jid: str) -> int:
        with self.q.mutex:
            items = sorted(self.q.queue, key=lambda it: (it[0], it[1]))
        for i, (_, _, (_, j, _)) in enumerate(items):
            if j == jid:
                return i + 1
        return 0

    # ------------------------------------------------------------------ worker
    def _progress(self, job: dict):
        last = {"t": 0.0}
        clock = {"step": None, "t": time.time()}
        run: dict[str, float] = {}  # how long each step of this run took: this computer's own pace

        def close(now: float | None = None) -> None:
            now = now or time.time()
            s = clock["step"]
            if s in RATE0:
                run[s] = run.get(s, 0.0) + now - clock["t"]
                job.setdefault("step_times", {})[s] = round(run[s], 2)
            clock["step"], clock["t"] = None, now

        def cb(frac: float, step: str, note: str | None = None):
            now = time.time()
            with self.lock:
                if step != clock["step"]:
                    close(now)
                    clock["step"], clock["t"] = step, now
                    job["step_t0"] = now
                job["progress"] = round(float(frac), 3)
                job["step"] = step
                job["step_name"] = note or STEP_NAMES.get(step, step)
                if now - last["t"] > 1.0 or step == "done" or note:
                    last["t"] = now
                    self._save(job)
        cb.close = close
        return cb

    def _loop(self) -> None:
        while True:
            _, _, (kind, jid, _) = self.q.get()
            job = self.get(jid)
            if job and kind == "lyrics":
                self.current = ("lyrics", jid, time.time())
                try:
                    self._lyrics(job)
                finally:
                    self.current = None
                continue
            if job and kind == "voices":
                self.current = ("voices", jid, time.time())
                try:
                    self._voices(job)
                finally:
                    self.current = None
                continue
            if not job or job.get("status") != "queued":
                continue  # deleted, or the same job queued twice (it already ran)
            job.pop("pending", None)
            with self.lock:
                job["status"] = "running"
                job["started"] = time.time()
                self.current = (kind, jid, job["started"])
            cb = self._progress(job)
            d = self._dir(jid)
            try:
                paused = False
                if kind == "full":
                    src = d / job["src"] if job.get("src") else None
                    if job.get("url") and not src:
                        from . import youtube

                        cb(0.0, "download")
                        path, title = youtube.download(
                            job["url"], d, progress=lambda f: cb(0.02 * f, "download"),
                            on_retry=lambda n, total: cb(0.0, "download", f"التحميل ما زبط، نعيد المحاولة ({n} من {total})…"),
                            on_length=lambda sec: job.update(duration=round(sec, 2)))
                        job["src"] = path.name
                        if job["name"] in ("", "من الرابط"):
                            job["name"] = title
                        src = path
                    if not job.get("duration") and src is not None:
                        job["duration"] = _length(src)
                    meta = pipeline.prepare(d, src, quality=job.get("quality", "hq"),
                                            double_pass=job.get("double_pass", False), progress=cb,
                                            meter=str((job.get("settings") or {}).get("meter") or "auto"))
                    job["has_video"] = bool(meta.get("has_video"))
                    job["duration"] = meta.get("duration")
                    if job.get("mark_first") and not job.get("finished"):
                        # the user marks the silences and the cuts first; the daf is added after that
                        pipeline.marking_files(d, gate=(job.get("settings") or {}).get("gate", True) is not False)
                        paused = True
                    else:
                        pipeline.render_job(d, job.get("settings"), job.get("gains"), progress=cb)
                elif kind == "render":
                    pipeline.render_job(d, job.get("settings"), job.get("gains"), progress=cb)
                elif kind == "video":
                    cb(0.5, "video")
                    pipeline.export_video(d, d / job["src"])
                cb.close()
                with self.lock:
                    if paused:
                        job.update(status="marking", step="marks", step_name=STEP_NAMES["marks"], progress=0.75)
                    else:
                        job.update(status="done", step="done", step_name=STEP_NAMES["done"], progress=1.0,
                                   finished=time.time(), version=job.get("version", 0) + 1)
                        job["elapsed"] = round(job["finished"] - job["started"], 1)
                    self._save(job)
            except Exception as e:  # noqa: BLE001
                log.error("job %s failed: %s\n%s", jid, e, traceback.format_exc())
                with self.lock:
                    job.update(status="error", step="error", step_name=STEP_NAMES["error"], message=str(e)[:400])
                    self._save(job)
            finally:
                self.current = None
