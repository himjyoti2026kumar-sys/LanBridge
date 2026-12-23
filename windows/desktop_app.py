import ctypes
import os
import socket
import sys
import threading
import time
import urllib.request

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

WINDOW_TITLE = "LanBridge v1.1 — HIM Production"
_MUTEX_HANDLE = None

if os.name == "nt":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "HIMProduction.LanBridge.Desktop.1.1"
        )
        _MUTEX_HANDLE = ctypes.windll.kernel32.CreateMutexW(
            None, False, "Global\\HIM_LanBridge_SingleInstance_v1"
        )
        if ctypes.windll.kernel32.GetLastError() == 183:
            hwnd = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)
                ctypes.windll.user32.SetForegroundWindow(hwnd)
            sys.exit(0)
    except Exception:
        pass

import uvicorn
import webview

from bridge_core import ASSETS_DIR, lan_app, state, ui_app
from security import save_config


def apply_win32_window_icon(title: str) -> None:
    """Inject our LanBridge .ico directly into the pywebview HWND titlebar & Alt+Tab icon."""
    if os.name != "nt":
        return
    ico = ASSETS_DIR / "app_icon.ico"
    if not ico.is_file():
        return
    try:
        user32 = ctypes.windll.user32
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


class DesktopAPI:
    def __init__(self) -> None:
        self._window = None

    def attach(self, window) -> None:
        self._window = window

    def choose_folder(self) -> str:
        if not self._window:
            return str(state.get_download_dir())
        dialog_type = (
            webview.FileDialog.FOLDER
            if hasattr(webview, "FileDialog")
            else webview.FOLDER_DIALOG
        )
        result = self._window.create_file_dialog(
            dialog_type, directory=str(state.get_download_dir())
        )
        if result and len(result) > 0:
            state.cfg["download_dir"] = result[0]
            save_config(state.cfg)
            return result[0]
        return str(state.get_download_dir())

    def play_intro_sound(self) -> bool:
        if os.name != "nt" or not state.cfg.get("intro_sound", True):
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


def main() -> None:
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

    js_api = DesktopAPI()
    window = webview.create_window(
        title=WINDOW_TITLE,
        url=f"http://127.0.0.1:{ui_port}",
        width=1000,
        height=770,
        min_size=(760, 600),
        background_color="#121212",
        js_api=js_api,
    )
    js_api.attach(window)

    def on_shown() -> None:
        threading.Thread(target=apply_win32_window_icon, args=(WINDOW_TITLE,), daemon=True).start()

    def on_closed() -> None:
        state.stop_services()
        ui_server.should_exit = True
        lan_server.should_exit = True

    window.events.shown += on_shown
    window.events.closed += on_closed
    webview.start(debug=False)
    on_closed()


if __name__ == "__main__":
    main()
