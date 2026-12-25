"""Fantasia CRP – entry point.

    python main.py             # native desktop window
    python main.py --browser   # dev mode: opens in the default browser instead
"""
from __future__ import annotations

import logging
import multiprocessing
import os
import sys
from logging.handlers import RotatingFileHandler

import config

# Must be set BEFORE nicegui is imported (NiceGUI's storage folder otherwise lands in the CWD).
config.NICEGUI_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("NICEGUI_STORAGE_PATH", str(config.NICEGUI_STORAGE_DIR))

# Low-resource & GPU crash prevention (for older / faulty hardware)
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
                      "--disable-gpu --disable-gpu-compositing --disable-software-rasterizer --disable-d3d11")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")

from nicegui import app, ui  # noqa: E402

from core.context import build_context  # noqa: E402
from core.excel_repo import RepoError  # noqa: E402
from ui.app import register_all  # noqa: E402

log = logging.getLogger("fantasia")

_ICON_PATH = config.ICON_FILE if config.ICON_FILE.exists() else config.LOGO_FILE
if _ICON_PATH.exists():
    app.native.start_args["icon"] = str(_ICON_PATH)

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("nicegui.app")
    except Exception:
        pass


# ============================================================================
# Single instance (rule 6)
# ============================================================================
class SingleInstance:
    """Windows: named mutex. Other OSes (dev only): exclusive lock on a temp file."""
    NAME = "FantasiaCRP_SingleInstance"

    def __init__(self) -> None:
        self._handle = None          # keep a reference for the whole process lifetime

    def acquire(self) -> bool:
        if sys.platform == "win32":
            import ctypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            k32.CreateMutexW.restype = ctypes.c_void_p
            self._handle = k32.CreateMutexW(None, False, f"Local\\{self.NAME}")
            return ctypes.get_last_error() != 183          # ERROR_ALREADY_EXISTS
        import fcntl
        import tempfile
        self._handle = open(os.path.join(tempfile.gettempdir(), self.NAME + ".lock"), "w")
        try:
            fcntl.flock(self._handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def fatal(message_ar: str, title: str = config.APP_NAME_AR) -> None:
    """Arabic error before the UI exists: native message box on Windows."""
    log.error(message_ar)
    if sys.platform == "win32":
        import ctypes
        # MB_ICONERROR | MB_TOPMOST | MB_RIGHT | MB_RTLREADING
        ctypes.windll.user32.MessageBoxW(None, message_ar, title, 0x10 | 0x40000 | 0x80000 | 0x100000)
    else:
        print(message_ar, file=sys.stderr)


def setup_logging() -> None:
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(config.LOG_DIR / "app.log", maxBytes=1_000_000,
                                  backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def _find_free_port(start: int = 8080) -> int:
    import socket
    for p in range(start, start + 50):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", p)) != 0:
                    return p
        except Exception:
            continue
    return start


def launch_gpu_safe_browser(url: str) -> None:
    """Launch Edge or Chrome in standalone 'app mode' with hardware GPU acceleration completely disabled."""
    import shutil
    import subprocess
    import webbrowser

    edge_paths = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
        shutil.which("msedge"),
    ]
    chrome_paths = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        shutil.which("chrome"),
    ]
    gpu_flags = [
        f"--app={url}",
        "--disable-gpu",
        "--disable-software-rasterizer",
        "--disable-gpu-compositing",
        "--disable-d3d11",
        "--renderer-process-limit=2",
        "--no-first-run",
        "--no-default-browser-check",
    ]

    for browser_exe in edge_paths + chrome_paths:
        if not browser_exe or not os.path.exists(browser_exe):
            continue
        try:
            subprocess.Popen([browser_exe] + gpu_flags)
            return
        except Exception as e:
            log.warning("Could not launch browser in app mode: %s", e)

    webbrowser.open(url)


def setup_auto_shutdown() -> None:
    """Automatically terminate Fantasia CRP process when all browser windows are closed."""
    import asyncio
    from nicegui import Client

    if "--server" in sys.argv or "--no-auto-shutdown" in sys.argv:
        return

    state = {"has_connected": False, "disconnected_at": None}

    async def monitor_clients() -> None:
        while True:
            await asyncio.sleep(1.0)
            if not state["has_connected"]:
                continue

            active = any(c.has_socket_connection for c in Client.instances.values())
            if active:
                state["disconnected_at"] = None
                continue

            now = asyncio.get_running_loop().time()
            if state["disconnected_at"] is None:
                state["disconnected_at"] = now
            elif now - state["disconnected_at"] >= 4.0:
                log.info("All client windows closed. Shutting down Fantasia CRP...")
                try:
                    app.shutdown()
                except Exception:
                    pass
                await asyncio.sleep(0.5)
                os._exit(0)

    @app.on_connect
    def _on_connect():
        state["has_connected"] = True
        state["disconnected_at"] = None

    @app.on_startup
    def _start_monitor():
        asyncio.create_task(monitor_clients())


# ============================================================================
# Startup
# ============================================================================
def main() -> None:
    setup_logging()
    setup_auto_shutdown()

    port = int(os.environ.get("FANTASIA_PORT", 8080))

    instance = SingleInstance()
    if not instance.acquire():
        # Check if the existing instance is responding on port
        import socket
        is_port_open = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1.0)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    is_port_open = True
        except Exception:
            pass

        if is_port_open:
            # Active session already running: seamlessly open the browser window
            launch_gpu_safe_browser(f"http://127.0.0.1:{port}")
            sys.exit(0)
        else:
            fatal("البرنامج يعمل بالفعل في الخلفية.\nإذا لم تفتح النافذة، يرجى إغلاق FantasiaCRP من إدارة المهام (Task Manager).")
            sys.exit(0)

    try:
        ctx = build_context()                    # creates / migrates academy.xlsx
    except RepoError as e:
        fatal(str(e))
        sys.exit(1)
    if config.ASSETS_DIR.exists():
        app.add_static_files("/assets", str(config.ASSETS_DIR))
    config.PAYMENT_SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    # Serve ONLY payment screenshots publicly — never the whole DATA_DIR (which contains academy.db, backups, logs).
    app.add_static_files("/data", str(config.PAYMENT_SCREENSHOTS_DIR))

    # ------------------------------------------------------------------
    # CSRF / same-origin guard (fix A4).
    # Native single-user desktop mode is inherently low-risk (localhost, one user),
    # so the guard only applies to browser/server mode. It rejects state-changing
    # HTTP requests that originate from a different host. NiceGUI's UI mutations
    # travel over a same-origin websocket, so cross-origin POST from a malicious
    # site is additionally blocked here.
    # ------------------------------------------------------------------
    if "--native" not in sys.argv:
        from fastapi.responses import JSONResponse

        @app.middleware("http")
        async def _csrf_same_origin_guard(request, call_next):
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                host = request.headers.get("host", "")
                allowed = {f"http://{host}", f"https://{host}"}
                origin = request.headers.get("origin")
                referer = request.headers.get("referer")
                if origin and origin not in allowed:
                    return JSONResponse(status_code=403, content={"detail": "طلب من مصدر غير مسموح (CSRF)"})
                if referer and not any(referer == a or referer.startswith(a + "/") for a in allowed):
                    return JSONResponse(status_code=403, content={"detail": "طلب من مصدر غير مسموح (CSRF)"})
            return await call_next(request)

    register_all(ctx)

    storage_secret = os.environ.get("FANTASIA_STORAGE_SECRET")
    if not storage_secret:
        import secrets
        secret_file = config.NICEGUI_STORAGE_DIR / "secret.key"
        if secret_file.exists():
            storage_secret = secret_file.read_text(encoding="utf-8").strip()
        if not storage_secret:
            storage_secret = secrets.token_urlsafe(32)
            secret_file.write_text(storage_secret, encoding="utf-8")

    port = int(os.environ.get("FANTASIA_PORT", 8080))
    native_mode = "--native" in sys.argv
    no_browser = "--no-browser" in sys.argv

    if native_mode:
        try:
            ui.run(
                title=config.APP_NAME_AR,
                language="ar",
                native=True,
                window_size=(1440, 900),
                reload=False,
                dark=False,
                show_welcome_message=False,
                storage_secret=storage_secret,
                favicon=str(_ICON_PATH) if _ICON_PATH.exists() else None,
            )
            return
        except Exception as e:
            log.warning("Native window failed (%s); falling back to Safe Browser Mode...", e)

    # Standard Safe/Low-Resource Mode: native=False, reload=False, port=8080
    if not no_browser:
        app.on_startup(lambda: launch_gpu_safe_browser(f"http://127.0.0.1:{port}"))

    ui.run(
        title=config.APP_NAME_AR,
        language="ar",
        native=False,
        reload=False,
        port=port,
        show=False,
        dark=False,
        show_welcome_message=False,
        storage_secret=storage_secret,
        favicon=str(_ICON_PATH) if _ICON_PATH.exists() else None,
    )


if __name__ in {"__main__", "__mp_main__"}:
    multiprocessing.freeze_support()
    # The native window runs in a child process that re-imports this module: only the parent starts the app.
    if multiprocessing.current_process().name == "MainProcess":
        main()
