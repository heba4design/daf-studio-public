"""استوديو الدف كبرنامج: نافذة خاصة فيه بأيقونة الدف، بدون متصفح.

The site still runs underneath (app.server, in a hidden child process) and this window shows it.
Closing the window stops both; while a song is being worked on it asks first. The desktop icon starts
this with pythonw (no black window). Where the window cannot open (no WebView2 / .NET), the site
opens in the browser as before (START.bat)."""
from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import os
import subprocess
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = "DafStudio.App"  # the taskbar shows the window under this (with the daf icon), like the shortcuts
PREFERRED_PORT = "8766"  # the same address every time, so the window keeps its theme and language
TITLE = {"ar": "استوديو الدف", "en": "Daf Studio"}
BG = {"dark": "#0e0b08", "light": "#f7f4ef"}
OPENING = {"ar": ("يفتح استوديو الدف…", "ثواني ويجهز"), "en": ("Opening Daf Studio…", "Ready in a few seconds")}
FAILED = {"ar": ("ما قدر البرنامج يشتغل", "التفاصيل محفوظة في هذا الملف:"),
          "en": ("The program could not start", "The details are saved in this file:")}
ASK_CLOSE = {
    "ar": ("في أغنية قيد العمل الحين.\nإقفال البرنامج يوقف العمل عليها، ويرجع يكمّلها لما ينفتح البرنامج مرة ثانية.",
           "إقفال البرنامج", "رجوع"),
    "en": ("A song is being worked on right now.\nClosing the program stops the work, and it carries on "
           "the next time the program opens.", "Close the program", "Go back"),
}
MENU_KEEP = {"cut", "copy", "paste", "pasteAndMatchStyle", "selectAll", "undo", "redo", "emoji"}


def _data_dir() -> Path:
    env = os.environ.get("DAF_DATA_DIR")
    if env:
        return Path(env)
    if (ROOT / "data" / "venv").is_dir():  # the installed copy keeps everything in its data folder
        return ROOT / "data"
    return Path.home() / "daf-studio-data"  # the same default as app.config


DATA = _data_dir()
LOGS = DATA / "logs"
PREFS_FILE = DATA / "desktop.json"
PREFS: dict = {}
log = logging.getLogger("daf.desktop")

if os.name == "nt":
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    u32.GetWindow.restype = wintypes.HWND
    u32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u32.IsWindowVisible.argtypes = [wintypes.HWND]
    u32.IsIconic.argtypes = [wintypes.HWND]
    u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.SetForegroundWindow.argtypes = [wintypes.HWND]


# ----------------------------------------------------------------------------- setup
def _setup() -> None:
    """The same surroundings START.bat gives the site: data folder, ffmpeg, UTF-8."""
    os.environ["DAF_DATA_DIR"] = str(DATA)
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for extra in (DATA / "ffmpeg" / "bin", Path(sys.executable).parent):
        if extra.is_dir():
            os.environ["PATH"] = str(extra) + os.pathsep + os.environ.get("PATH", "")
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001
        pass


def _setup_log() -> None:
    """A log file (pythonw has no console to print to). Only the copy that opens the window writes it."""
    LOGS.mkdir(parents=True, exist_ok=True)
    stream = open(LOGS / "desktop.log", "w", encoding="utf-8", buffering=1)  # noqa: SIM115
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(stream)])


def _load_prefs() -> dict:
    try:
        p = json.loads(PREFS_FILE.read_text(encoding="utf-8"))
        return p if isinstance(p, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_prefs() -> None:
    try:
        PREFS_FILE.write_text(json.dumps(PREFS, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


# ----------------------------------------------------------------------------- one copy only
_KEEP: list = []


def _first_copy() -> bool:
    """False when the program is already open (on the same data folder)."""
    name = "Local\\DafStudio-" + hashlib.sha1(str(DATA.resolve()).lower().encode("utf-8")).hexdigest()[:16]
    handle = k32.CreateMutexW(None, False, name)
    already = ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
    _KEEP.append(handle)
    return not already


def _show_other() -> None:
    """Opened twice: bring the window that is already open to the front instead of a second one."""
    pid = _load_prefs().get("pid")
    if not pid:
        return
    found: list = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _lparam):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd) and not u32.GetWindow(hwnd, 4):  # GW_OWNER
            found.append(hwnd)
            return False
        return True

    for _ in range(24):  # it may still be opening
        u32.EnumWindows(each, 0)
        if found:
            if u32.IsIconic(found[0]):
                u32.ShowWindow(found[0], 9)  # SW_RESTORE
            u32.SetForegroundWindow(found[0])
            return
        time.sleep(0.25)


# ----------------------------------------------------------------------------- the site underneath
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _status(url: str, timeout: float = 1.5) -> dict | None:
    try:
        with _NO_PROXY.open(url + "/api/status", timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d if isinstance(d, dict) and "models" in d else None
    except Exception:  # noqa: BLE001
        return None


def _url_file(newer_than: float = 0.0) -> str | None:
    f = DATA / "running.json"
    try:
        if f.stat().st_mtime < newer_than:
            return None
        return json.loads(f.read_text(encoding="utf-8"))["url"]
    except Exception:  # noqa: BLE001
        return None


def _running() -> str | None:
    """A Daf Studio already running on this data folder (for example from START.bat)."""
    url = _url_file()
    return url if url and _status(url) else None


def _console_python() -> str:
    py = Path(sys.executable)
    return str(py.with_name("python.exe")) if py.name.lower() == "pythonw.exe" else str(py)


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _IoCounters(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                               "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _ExtLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits), ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class Server:
    """The site under the window: our own hidden copy (stops with the window), or one already running
    (left running when the window closes)."""

    def __init__(self) -> None:
        self.url: str | None = None
        self.own = False
        self.proc: subprocess.Popen | None = None
        self.job = None
        self.t0 = 0.0
        self.quitting = False
        self.was_busy = False

    def start(self) -> None:
        env = dict(os.environ)
        env.setdefault("DAF_PORT", PREFERRED_PORT)
        self.t0 = time.time()
        with open(LOGS / "server.log", "w", encoding="utf-8") as out:
            # no window of its own (ffmpeg & co. inherit that), and started paused until it is tied to us
            self.proc = subprocess.Popen([_console_python(), "-m", "app.server", "--no-browser"], cwd=str(ROOT),
                                         env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                         creationflags=subprocess.CREATE_NO_WINDOW | 0x4)  # | CREATE_SUSPENDED
        self.own = True
        self.job = self._tie(self.proc)
        log.info("site started (pid %s)", self.proc.pid)

    @staticmethod
    def _tie(proc: subprocess.Popen):
        """The child and everything it starts stop when this program stops, even if it is killed."""
        job = None
        handle = wintypes.HANDLE(int(proc._handle))  # noqa: SLF001
        try:
            job = k32.CreateJobObjectW(None, None)
            info = _ExtLimits()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            if not k32.AssignProcessToJobObject(job, handle):
                log.warning("could not tie the site to the window (%s)", ctypes.get_last_error())
        except Exception:  # noqa: BLE001
            log.exception("job object")
        finally:
            ntdll.NtResumeProcess(handle)
        return job

    def wait(self, timeout: float = 300) -> str | None:
        end = time.time() + timeout
        while time.time() < end and not self.quitting:
            if self.proc.poll() is not None:  # it stopped: maybe another copy was already running
                log.warning("site stopped (code %s)", self.proc.returncode)
                self.own = False
                return _running()
            url = _url_file(self.t0 - 2)
            if url and _status(url, 1.0):
                return url
            time.sleep(0.25)
        return None

    def watch(self) -> None:
        while not self.quitting:
            st = _status(self.url, 3.0) if self.url else None
            if st is not None:
                self.was_busy = bool(st.get("busy"))
            time.sleep(3)

    def busy(self) -> bool:
        if not (self.own and self.url):
            return False  # a copy we did not start keeps running anyway
        st = _status(self.url, 1.5)
        return bool(st.get("busy")) if st is not None else self.was_busy

    def stop(self) -> None:
        self.quitting = True
        if self.job:
            k32.TerminateJobObject(self.job, 0)
            k32.CloseHandle(self.job)
            self.job = None
        elif self.own and self.proc and self.proc.poll() is None:
            self.proc.kill()


# ----------------------------------------------------------------------------- the window
LOGO = ('<svg viewBox="0 0 64 64" width="84" height="84" aria-hidden="true">'
        '<circle cx="32" cy="32" r="29" fill="none" stroke="#e0a93f" stroke-width="5"/>'
        '<circle cx="32" cy="32" r="21" fill="#ecd9b5" opacity=".9"/>'
        '<g fill="#e0a93f" stroke="#100d0a" stroke-width=".8"><circle cx="32" cy="4.5" r="3"/>'
        '<circle cx="59.5" cy="32" r="3"/><circle cx="32" cy="59.5" r="3"/><circle cx="4.5" cy="32" r="3"/></g></svg>')


def _page(theme: str, lang: str, title: str, line: str, extra: str = "", pulse: bool = True) -> str:
    fg, muted = ("#f3ece2", "#a69684") if theme == "dark" else ("#2a2119", "#6b6055")
    anim = "svg{animation:b 1.6s ease-in-out infinite}@keyframes b{50%{transform:scale(.93);opacity:.75}}" if pulse else ""
    return (f'<!DOCTYPE html><html lang="{lang}" dir="{"ltr" if lang == "en" else "rtl"}"><head><meta charset="utf-8">'
            f"<style>html,body{{margin:0;height:100%;background:{BG[theme]};color:{fg};"
            f'font-family:"Segoe UI",Tahoma,sans-serif}}body{{display:flex;flex-direction:column;align-items:center;'
            f"justify-content:center;gap:12px;user-select:none;cursor:default}}{anim}"
            f"h1{{font-size:21px;font-weight:600;margin:8px 0 0}}p{{margin:0;color:{muted};font-size:14.5px;"
            f"text-align:center;line-height:1.7;max-width:620px;padding:0 24px}}"
            f"code{{direction:ltr;unicode-bidi:embed;user-select:text;font-size:13px}}</style></head>"
            f"<body>{LOGO}<h1>{title}</h1><p>{line}</p>{extra}</body></html>")


# the page tells the window its title (Arabic / English) and theme, for the title bar and the next start
WATCH_JS = """(function () {
  if (window.__dafDesk) return; window.__dafDesk = 1;
  function send() {
    try { var d = document.documentElement;
      window.pywebview.api.state(document.title || "", d.getAttribute("data-theme") || "", d.lang || ""); } catch (e) { }
  }
  function go() {
    send();
    new MutationObserver(send).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });
    var t = document.querySelector("title");
    if (t) new MutationObserver(send).observe(t, { childList: true, characterData: true, subtree: true });
  }
  if (window.pywebview && window.pywebview.api && window.pywebview.api.state) go();
  else window.addEventListener("pywebviewready", go);
})();"""


class Api:
    """What the page may call: only its title, theme and language (nothing else is exposed)."""

    def __init__(self) -> None:
        self._win = None
        self._title = ""

    def state(self, title: str = "", theme: str = "", lang: str = "") -> None:
        if theme in BG and theme != PREFS.get("theme"):
            PREFS["theme"] = theme
            _title_bar(self._win)
        if lang in TITLE:
            PREFS["lang"] = lang
        title = str(title or "").strip()[:80]
        if title and title != self._title and self._win is not None:
            self._title = title
            self._win.set_title(title)


def _title_bar(win) -> None:
    """The title bar follows the site's theme (black or white), not the Windows one."""
    try:
        from System import Action

        form = win.native
        form.Invoke(Action(form.update_title_bar_theme))
    except Exception:  # noqa: BLE001
        log.exception("title bar")


def _work_area() -> tuple[int, int]:
    rect = wintypes.RECT()
    if not u32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
        return 1366, 728
    w, h = rect.right - rect.left, rect.bottom - rect.top
    try:
        if u32.IsProcessDPIAware():  # physical pixels: the window sizes below are logical ones
            scale = u32.GetDpiForSystem() / 96.0
            w, h = int(w / scale), int(h / scale)
    except Exception:  # noqa: BLE001
        pass
    return w, h


def _size() -> tuple[int, int, bool]:
    aw, ah = _work_area()
    saved = PREFS.get("size")
    w, h = saved if isinstance(saved, list) and len(saved) == 2 else (1280, 860)
    maxed = bool(PREFS.get("maximized")) or (not saved and (aw < 1320 or ah < 900))
    return max(480, min(int(w), aw)), max(560, min(int(h), ah)), maxed


def _menu(sender, args) -> None:
    """Right-click: cut / copy / paste where text is typed or selected; no browser menu elsewhere."""
    try:
        target = args.ContextMenuTarget
        if not (target.IsEditable or target.HasSelection):
            args.Handled = True
            return
        items = args.MenuItems
        for i in range(items.Count - 1, -1, -1):
            if str(items[i].Kind) != "Separator" and str(items[i].Name) not in MENU_KEEP:
                items.RemoveAt(i)
        i, prev_sep = 0, True
        while i < items.Count:  # no separator first, last, or twice in a row
            sep = str(items[i].Kind) == "Separator"
            if sep and prev_sep:
                items.RemoveAt(i)
                continue
            prev_sep, i = sep, i + 1
        while items.Count and str(items[items.Count - 1].Kind) == "Separator":
            items.RemoveAt(items.Count - 1)
        if not items.Count:
            args.Handled = True
    except Exception:  # noqa: BLE001
        log.exception("context menu")


def _permission(sender, args) -> None:
    """Several downloads one after another (MP3, then WAV...) from the program's own site: allowed,
    instead of being blocked after the first one."""
    try:
        log.info("permission asked: %s", args.PermissionKind)
        if str(args.PermissionKind) == "MultipleAutomaticDownloads" and str(args.Uri).startswith("http://127.0.0.1:"):
            from Microsoft.Web.WebView2.Core import CoreWebView2PermissionState

            args.State = CoreWebView2PermissionState.Allow
    except Exception:  # noqa: BLE001
        log.exception("permission")


def _patch_webview(lang: str) -> None:
    """The browser part speaks the program's language and keeps the text menus (cut / copy / paste);
    the title bar takes the site's theme."""
    from webview.platforms import edgechromium as ec
    from webview.platforms import winforms

    winforms.BrowserView.BrowserForm.is_dark_theme = lambda self: PREFS.get("theme", "dark") != "light"

    props0, ready0 = ec.CoreWebView2CreationProperties, ec.EdgeChrome.on_webview_ready

    def props():  # the language has to be there before the browser part starts
        p = props0()
        try:
            p.Language = "ar" if lang == "ar" else "en-US"
        except Exception:  # noqa: BLE001
            log.exception("webview language")
        return p

    def ready(self, sender, args):
        ready0(self, sender, args)
        try:
            if args.IsSuccess:
                sender.CoreWebView2.Settings.AreDefaultContextMenusEnabled = True
                sender.CoreWebView2.ContextMenuRequested += _menu
                sender.CoreWebView2.PermissionRequested += _permission
        except Exception:  # noqa: BLE001
            log.exception("context menu setup")

    down0 = ec.EdgeChrome.on_download_starting

    def download(self, sender, args):
        """Where to save a download: the Downloads folder, the file's own type first (so .mp3 / .wav / .mp4
        stays on the name)."""
        try:
            from System.Windows.Forms import DialogResult, SaveFileDialog

            path = str(args.ResultFilePath)
            name = os.path.basename(path)
            ext = os.path.splitext(name)[1].lstrip(".").lower()
            every = "كل الملفات" if lang == "ar" else "All files"
            dialog = SaveFileDialog()
            dialog.InitialDirectory = os.path.dirname(path)
            dialog.Filter = (f"{ext.upper()} (*.{ext})|*.{ext}|" if ext else "") + f"{every} (*.*)|*.*"
            dialog.DefaultExt, dialog.AddExtension, dialog.OverwritePrompt = ext, True, True
            dialog.FileName = name
            if dialog.ShowDialog(self.form) == DialogResult.OK:
                args.ResultFilePath = dialog.FileName
            else:
                args.Cancel = True
        except Exception:  # noqa: BLE001
            log.exception("download dialog")
            down0(self, sender, args)

    ec.CoreWebView2CreationProperties = props
    ec.EdgeChrome.on_webview_ready = ready
    ec.EdgeChrome.on_download_starting = download


def _ask_close(win) -> bool:
    """The question before closing while a song is being worked on, in the program's language.
    True: close."""
    from System.Drawing import Font, Size
    from System.Windows.Forms import (AnchorStyles, AutoSizeMode, Button, DialogResult, FlowDirection,
                                      FlowLayoutPanel, Form, FormBorderStyle, FormStartPosition, Label, Padding,
                                      RightToLeft)

    lang = PREFS.get("lang") if PREFS.get("lang") in TITLE else "ar"
    text, quit_text, back_text = ASK_CLOSE[lang]
    f = Form()
    try:
        s = f.DeviceDpi / 96.0
    except Exception:  # noqa: BLE001
        s = 1.0
    f.Text = TITLE[lang]
    f.Font = Font("Segoe UI", 10.5)
    f.FormBorderStyle = FormBorderStyle.FixedDialog
    f.StartPosition = FormStartPosition.CenterParent
    f.MaximizeBox = f.MinimizeBox = f.ShowInTaskbar = False
    f.AutoSize, f.AutoSizeMode = True, AutoSizeMode.GrowAndShrink
    if lang == "ar":
        f.RightToLeft, f.RightToLeftLayout = RightToLeft.Yes, True
    col = FlowLayoutPanel()
    col.FlowDirection, col.WrapContents = FlowDirection.TopDown, False
    col.AutoSize, col.AutoSizeMode = True, AutoSizeMode.GrowAndShrink
    col.Padding = Padding(int(22 * s), int(20 * s), int(22 * s), int(16 * s))
    msg = Label()
    msg.AutoSize, msg.MaximumSize, msg.Text = True, Size(int(500 * s), 0), text
    msg.Margin = Padding(0, 0, 0, int(18 * s))
    row = FlowLayoutPanel()
    row.AutoSize, row.AutoSizeMode, row.WrapContents = True, AutoSizeMode.GrowAndShrink, False
    row.Anchor = AnchorStyles.Right
    row.Margin = Padding(0)
    buttons = []
    for label, result in ((quit_text, DialogResult.Yes), (back_text, DialogResult.No)):
        b = Button()
        b.Text, b.DialogResult = label, result
        b.AutoSize, b.AutoSizeMode = True, AutoSizeMode.GrowAndShrink
        b.Padding = Padding(int(12 * s), int(4 * s), int(12 * s), int(4 * s))
        b.Margin = Padding(int(8 * s), 0, 0, 0)
        row.Controls.Add(b)
        buttons.append(b)
    col.Controls.Add(msg)
    col.Controls.Add(row)
    f.Controls.Add(col)
    f.AcceptButton = f.CancelButton = buttons[1]  # Enter / Esc: go back
    f.ActiveControl = buttons[1]
    try:
        try:
            result = f.ShowDialog(win.native)
        except Exception:  # noqa: BLE001
            result = f.ShowDialog()
        return result == DialogResult.Yes
    finally:
        f.Dispose()


def _closing(win, srv: Server):
    if srv.quitting:
        return None
    try:
        if srv.busy() and not _ask_close(win):
            return False  # stay open
    except Exception:  # noqa: BLE001
        log.exception("close question")
    srv.quitting = True
    try:
        w, h = int(win.width), int(win.height)
        if not PREFS.get("maximized") and w >= 480 and h >= 400:  # not when closed while minimized
            PREFS["size"] = [w, h]
    except Exception:  # noqa: BLE001
        pass
    return None


def _loaded(win, srv: Server) -> None:
    try:
        if srv.url and (win.get_current_url() or "").startswith(srv.url):
            win.run_js(WATCH_JS)
    except Exception:  # noqa: BLE001
        log.exception("page loaded")


def _boot(win, srv: Server) -> None:
    url = srv.url or srv.wait()
    if srv.quitting:
        return
    lang = PREFS.get("lang") if PREFS.get("lang") in TITLE else "ar"
    theme = PREFS.get("theme") if PREFS.get("theme") in BG else "dark"
    if not url:
        title, line = FAILED[lang]
        path = LOGS / "server.log"
        win.load_html(_page(theme, lang, title, line, f"<p><code>{path}</code></p>", pulse=False))
        return
    srv.url = url
    log.info("showing %s", url)
    win.load_url(url + "/")
    threading.Thread(target=srv.watch, daemon=True).start()


def _window_ok() -> bool:
    """WebView2 (the Edge engine Windows ships) draws the page; without it the browser is used."""
    try:
        import webview  # noqa: F401
        from webview.platforms import winforms

        if winforms.renderer != "edgechromium":
            log.warning("window engine is %s, not WebView2", winforms.renderer)
            return False
        return True
    except Exception:  # noqa: BLE001
        log.exception("the window cannot open on this computer")
        return False


def _browser_mode() -> None:
    """As before: the site in the browser, with its black window to close it."""
    bat = ROOT / "START.bat"
    cmd = ["cmd.exe", "/c", str(bat)] if bat.is_file() else [_console_python(), "-m", "app.server"]
    subprocess.Popen(cmd, cwd=str(ROOT), creationflags=subprocess.CREATE_NEW_CONSOLE)


def _window(srv: Server) -> None:
    import webview

    webview.settings["ALLOW_DOWNLOADS"] = True  # a save dialog for the downloads
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True  # source links open in the browser
    lang = PREFS.get("lang") if PREFS.get("lang") in TITLE else "ar"
    theme = PREFS.get("theme") if PREFS.get("theme") in BG else "dark"
    _patch_webview(lang)
    width, height, maxed = _size()
    api = Api()
    win = webview.create_window(TITLE[lang], html=_page(theme, lang, *OPENING[lang]), js_api=api,
                                width=width, height=height, min_size=(480, 560), maximized=maxed,
                                background_color=BG[theme], text_select=True, zoomable=True)
    api._win = win  # noqa: SLF001
    win.events.closing += lambda: _closing(win, srv)
    win.events.loaded += lambda: _loaded(win, srv)
    win.events.maximized += lambda: PREFS.update(maximized=True)
    win.events.restored += lambda: PREFS.update(maximized=False)
    icon = next((str(p) for p in (ROOT / "installer" / "daf.ico", DATA / "daf.ico") if p.is_file()), None)
    webview.start(_boot, (win, srv), private_mode=False, storage_path=str(DATA / "webview"), icon=icon,
                  localization={"windows.fileFilter.allFiles": "كل الملفات" if lang == "ar" else "All files"})


def main() -> None:
    if os.name != "nt":  # the window is made for Windows; elsewhere the site opens in the browser
        from . import server

        server.main()
        return
    _setup()
    if not _first_copy():  # already open: show that window instead of a second one
        _show_other()
        return
    _setup_log()
    PREFS.update(_load_prefs())
    PREFS["pid"] = os.getpid()
    _save_prefs()
    if not _window_ok():
        _browser_mode()
        return
    srv = Server()
    srv.url = _running()
    if srv.url:
        log.info("using the copy already running at %s", srv.url)
    else:
        srv.start()
    try:
        _window(srv)
    except Exception:  # noqa: BLE001
        log.exception("window failed: opening in the browser")
        srv.stop()
        _browser_mode()
    finally:
        srv.stop()
        PREFS.pop("pid", None)
        _save_prefs()
        log.info("closed")


if __name__ == "__main__":
    try:
        main()
    finally:
        logging.shutdown()
        os._exit(0)  # nothing left behind (the window's helper threads)
