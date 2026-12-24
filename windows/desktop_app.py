import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

WINDOW_TITLE = "LanBridge — HIM Production"
MUTEX_NAME = "Global\\HIM_LanBridge_SingleInstance_v1"
APP_USER_MODEL_ID = "HIMProduction.LanBridge.Desktop.2.0"


def resource_base() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


ASSETS_DIR = resource_base() / "assets"


def _isolated_user32():
    from ctypes import wintypes
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    u32.FindWindowW.restype = wintypes.HWND
    u32.LoadImageW.argtypes = [
        wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    u32.LoadImageW.restype = wintypes.HANDLE
    u32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u32.SendMessageW.restype = ctypes.c_ssize_t
    u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.ShowWindow.restype = wintypes.BOOL
    u32.SetForegroundWindow.argtypes = [wintypes.HWND]
    u32.SetForegroundWindow.restype = wintypes.BOOL
    return u32


def apply_win32_window_icon(title: str) -> None:
    """Inject LanBridge .ico into the pywebview HWND titlebar & Alt+Tab switcher."""
    if os.name != "nt":
        return
    ico = ASSETS_DIR / "app_icon.ico"
    if not ico.is_file():
        return
    try:
        user32 = _isolated_user32()
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        WM_SETICON = 0x0080
        for _ in range(30):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                h_big = user32.LoadImageW(None, str(ico), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
                h_small = user32.LoadImageW(None, str(ico), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
                if h_big:
                    user32.SendMessageW(hwnd, WM_SETICON, 1, h_big)
                if h_small:
                    user32.SendMessageW(hwnd, WM_SETICON, 0, h_small)
                return
            time.sleep(0.1)
    except Exception:
        pass


def focus_existing_ui_window() -> bool:
    if os.name != "nt":
        return False
    try:
        user32 = _isolated_user32()
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


# ==============================================================================
# MODE A: EPHEMERAL UI CHILD PROCESS (--ui-window <url>)
# Closing this window exits the child process and unloads Edge WebView2 RAM!
# ==============================================================================
class ChildDesktopAPI:
    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._window = None

    def attach(self, window) -> None:
        self._window = window

    def _post_json(self, path: str, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self._base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def choose_folder(self) -> str:
        if not self._window:
            return ""
        current_dir = str(Path.home() / "Downloads" / "LanBridge")
        try:
            with urllib.request.urlopen(f"{self._base_url}/api/local/status", timeout=2.0) as resp:
                st = json.loads(resp.read().decode("utf-8"))
                if st.get("download_dir"):
                    current_dir = st["download_dir"]
        except Exception:
            pass

        import webview
        dialog_type = (
            webview.FileDialog.FOLDER
            if hasattr(webview, "FileDialog")
            else webview.FOLDER_DIALOG
        )
        result = self._window.create_file_dialog(dialog_type, directory=current_dir)
        if result and len(result) > 0:
            chosen = result[0]
            try:
                self._post_json("/api/local/settings", {"download_dir": chosen})
            except Exception:
                pass
            return chosen
        return current_dir

    def play_intro_sound(self) -> bool:
        if os.name != "nt":
            return False
        wav = ASSETS_DIR / "intro_sound.wav"
        if not wav.is_file():
            return False
        try:
            import winsound
            winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
            return True
        except Exception:
            return False

    def quit_app(self) -> bool:
        try:
            self._post_json("/api/local/quit", {})
        except Exception:
            pass
        if self._window:
            try:
                self._window.destroy()
            except Exception:
                pass
        return True


def run_ui_child(url: str) -> None:
    if os.name == "nt":
        try:
            ctypes.WinDLL("shell32", use_last_error=True).SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass

    import webview

    base_url = url.split("?", 1)[0]
    js_api = ChildDesktopAPI(base_url)
    window = webview.create_window(
        title=WINDOW_TITLE,
        url=url,
        width=920,
        height=720,
        min_size=(680, 560),
        background_color="#121212",
        js_api=js_api,
    )
    js_api.attach(window)

    def on_shown() -> None:
        threading.Thread(target=apply_win32_window_icon, args=(WINDOW_TITLE,), daemon=True).start()

    window.events.shown += on_shown
    webview.start(debug=False)


# ==============================================================================
# MODE B: LOW-RAM BACKGROUND HOST + SYSTEM TRAY (Default / --tray at Boot)
# ==============================================================================
class UIWindowController:
    """Spawns & tears down the WebView2 UI child process so closing releases all browser RAM."""

    def __init__(
        self,
        ui_port: int,
        should_minimize_to_tray,
        on_full_quit,
        on_minimized_to_tray,
    ) -> None:
        self._ui_port = ui_port
        self._should_minimize_to_tray = should_minimize_to_tray
        self._on_full_quit = on_full_quit
        self._on_minimized_to_tray = on_minimized_to_tray
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._shutting_down = False
        self._notified_tray_once = False

    def open_ui(self, skip_intro: bool = False) -> None:
        with self._lock:
            if self._shutting_down:
                return
            if self._proc is not None and self._proc.poll() is None:
                focus_existing_ui_window()
                return

            qs = "?from_tray=1" if skip_intro else ""
            url = f"http://127.0.0.1:{self._ui_port}/{qs}"
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--ui-window", url]
                kwargs = {}
            else:
                cmd = [sys.executable, str(Path(__file__).resolve()), "--ui-window", url]
                kwargs = (
                    {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
                    if os.name == "nt"
                    else {}
                )

            proc = subprocess.Popen(cmd, **kwargs)
            self._proc = proc
            threading.Thread(target=self._watch_child, args=(proc,), daemon=True).start()

    def _watch_child(self, proc: subprocess.Popen) -> None:
        proc.wait()
        with self._lock:
            if self._proc is proc:
                self._proc = None
            shutting_down = self._shutting_down
        if shutting_down:
            return
        if not self._should_minimize_to_tray():
            self._on_full_quit()
        elif not self._notified_tray_once:
            self._notified_tray_once = True
            self._on_minimized_to_tray()

    def close_ui(self) -> None:
        with self._lock:
            self._shutting_down = True
            proc = self._proc
            self._proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_local_ui(port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/api/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.4) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.06)


def run_tray_host(start_in_tray: bool) -> None:
    _mutex_handle = None
    if os.name == "nt":
        from tray_win import signal_existing_tray_open
        try:
            from ctypes import wintypes
            _shell32 = ctypes.WinDLL("shell32", use_last_error=True)
            _shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
            _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            _kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
            _kernel32.CreateMutexW.restype = wintypes.HANDLE
            _mutex_handle = _kernel32.CreateMutexW(None, False, MUTEX_NAME)
            if ctypes.get_last_error() == 183:
                if not start_in_tray:
                    if not signal_existing_tray_open():
                        focus_existing_ui_window()
                sys.exit(0)
        except Exception:
            pass

    import uvicorn
    from bridge_core import lan_app, state, ui_app
    from startup_win import is_startup_enabled

    ui_port = get_free_port()
    lan_port = int(state.cfg["port"])

    ui_server = uvicorn.Server(
        uvicorn.Config(
            ui_app,
            host="127.0.0.1",
            port=ui_port,
            log_config=None,
            access_log=False,
        )
    )
    lan_server = uvicorn.Server(
        uvicorn.Config(
            lan_app,
            host="0.0.0.0",
            port=lan_port,
            ssl_certfile=str(state.cert_path),
            ssl_keyfile=str(state.key_path),
            log_config=None,
            access_log=False,
        )
    )

    threading.Thread(target=ui_server.run, daemon=True).start()
    threading.Thread(target=lan_server.run, daemon=True).start()
    wait_for_local_ui(ui_port)
    state.start_services()

    if os.name != "nt":
        run_ui_child(f"http://127.0.0.1:{ui_port}/")
        state.stop_services()
        ui_server.should_exit = True
        lan_server.should_exit = True
        return

    from tray_win import WindowsSystemTray

    tray_ref: list[Optional[WindowsSystemTray]] = [None]
    has_opened_once = [not start_in_tray]

    def stop_all() -> None:
        ui_ctrl.close_ui()
        state.stop_services()
        ui_server.should_exit = True
        lan_server.should_exit = True

    def on_request_quit() -> None:
        if tray_ref[0]:
            tray_ref[0].request_quit()

    def on_minimized_balloon() -> None:
        if tray_ref[0]:
            tray_ref[0].notify_balloon(
                "LanBridge Running in System Tray",
                "WebView2 UI unloaded to save RAM. Clipboard sync stays active — right-click tray icon to Quit.",
            )

    ui_ctrl = UIWindowController(
        ui_port=ui_port,
        should_minimize_to_tray=lambda: bool(state.cfg.get("minimize_to_tray", True)),
        on_full_quit=on_request_quit,
        on_minimized_to_tray=on_minimized_balloon,
    )
    state.on_request_quit = on_request_quit
    state.on_status_changed = lambda: tray_ref[0].refresh_tooltip() if tray_ref[0] else None

    def handle_open_ui() -> None:
        skip = has_opened_once[0]
        has_opened_once[0] = True
        ui_ctrl.open_ui(skip_intro=skip)

    def handle_push_clip() -> None:
        text = (state.clipboard.get_text() or "").strip()
        if text:
            res = state.send_text_to_phones(text, source_label="Tray Push", update_pc_clip=False)
            if tray_ref[0]:
                tray_ref[0].notify_balloon(
                    "LanBridge Clipboard",
                    "Sent current Ctrl+C to Android!" if res.get("delivered") else "Queued — will deliver when Android reconnects.",
                )
        elif tray_ref[0]:
            tray_ref[0].notify_balloon("LanBridge Clipboard", "Windows clipboard has no text right now.")

    def handle_toggle_sync() -> None:
        enabled = state.toggle_auto_sync()
        if tray_ref[0]:
            tray_ref[0].notify_balloon(
                "LanBridge Auto-Sync",
                "PC Ctrl+C → Phone sync is ON." if enabled else "PC Ctrl+C → Phone sync is PAUSED.",
            )

    def handle_toggle_startup() -> None:
        enabled = state.toggle_startup()
        if tray_ref[0]:
            tray_ref[0].notify_balloon(
                "LanBridge Startup",
                "Added to Windows Startup (Silent Tray)." if enabled else "Removed from Windows Startup.",
            )

    def get_tooltip() -> str:
        n = len(state.connected_devices())
        sync = "ON" if state.cfg.get("auto_sync_pc_to_phone", True) else "Paused"
        return f"LanBridge v2.0 — {n} phone(s) · Sync {sync}"

    tray = WindowsSystemTray(
        icon_path=ASSETS_DIR / "app_icon.ico",
        on_open_ui=handle_open_ui,
        on_push_clip=handle_push_clip,
        on_toggle_sync=handle_toggle_sync,
        on_toggle_startup=handle_toggle_startup,
        on_quit=stop_all,
        get_sync_enabled=lambda: bool(state.cfg.get("auto_sync_pc_to_phone", True)),
        get_startup_enabled=is_startup_enabled,
        get_tooltip=get_tooltip,
    )
    tray_ref[0] = tray

    def on_tray_ready() -> None:
        if not start_in_tray:
            ui_ctrl.open_ui(skip_intro=False)

    tray.run_forever(on_ready=on_tray_ready)
    stop_all()


def main() -> None:
    args = sys.argv[1:]
    if "--ui-window" in args:
        idx = args.index("--ui-window")
        if idx + 1 < len(args):
            run_ui_child(args[idx + 1])
            return
    start_in_tray = ("--tray" in args) or ("--minimized" in args)
    run_tray_host(start_in_tray=start_in_tray)


if __name__ == "__main__":
    main()
