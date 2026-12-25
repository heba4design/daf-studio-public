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
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import config, pipeline

log = logging.getLogger("daf.jobs")

STEP_NAMES = {
    "queued": "في الانتظار", "download": "تنزيل من الرابط", "decode": "قراءة الملف", "separate": "فصل الصوت عن الموسيقى",
    "clean": "تنظيف مضاعف للصوت", "analyze": "تحليل الإيقاع والسكتات", "arrange": "توزيع الدف", "render": "عزف الدف والتصفيق",
    "export": "المكساج والتصدير", "video": "تجهيز الفيديو", "done": "جاهز", "error": "صار خطأ",
    "marks": "بانتظار تحديدك للسكتات والقص",
}


class JobManager:
    def __init__(self) -> None:
        self.jobs: dict[str, dict] = {}
        self.q: queue.PriorityQueue = queue.PriorityQueue()
        self._seq = itertools.count()
        self.lock = threading.RLock()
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

        def cb(frac: float, step: str, note: str | None = None):
            now = time.time()
            with self.lock:
                job["progress"] = round(float(frac), 3)
                job["step"] = step
                job["step_name"] = note or STEP_NAMES.get(step, step)
                if now - last["t"] > 1.0 or step == "done" or note:
                    last["t"] = now
                    self._save(job)
        return cb

    def _loop(self) -> None:
        while True:
            _, _, (kind, jid, _) = self.q.get()
            job = self.get(jid)
            if not job or job.get("status") != "queued":
                continue  # deleted, or the same job queued twice (it already ran)
            job.pop("pending", None)
            with self.lock:
                job["status"] = "running"
                job["started"] = time.time()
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
                            on_retry=lambda n, total: cb(0.0, "download", f"التحميل ما زبط، نعيد المحاولة ({n} من {total})…"))
                        job["src"] = path.name
                        if job["name"] in ("", "من الرابط"):
                            job["name"] = title
                        src = path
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
