import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from typing import Callable, Optional

TRAY_CLASS_NAME = "HIM_LanBridge_TrayHost_v1"

WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_QUERYENDSESSION = 0x0011
WM_ENDSESSION = 0x0016
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B

WM_APP = 0x8000
WM_TRAYICON = WM_APP + 1
WM_SHOW_UI = WM_APP + 2
WM_QUIT_APP = WM_APP + 3
WM_SHOW_BALLOON = WM_APP + 4
WM_REFRESH_TIP = WM_APP + 5

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
NIIF_INFO = 0x00000001
NIIF_NOSOUND = 0x00000010

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
IDI_APPLICATION = 32512

MF_STRING = 0x0000
MF_CHECKED = 0x0008
MF_SEPARATOR = 0x0800

TPM_LEFTALIGN = 0x0000
TPM_RIGHTBUTTON = 0x0002
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100

ID_OPEN_UI = 1001
ID_PUSH_CLIP = 1002
ID_TOGGLE_SYNC = 1003
ID_TOGGLE_STARTUP = 1004
ID_QUIT = 1005


if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROCTYPE = ctypes.WINFUNCTYPE(
        LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HICON),
            ("szTip", wintypes.WCHAR * 128),
            ("dwState", wintypes.DWORD),
            ("dwStateMask", wintypes.DWORD),
            ("szInfo", wintypes.WCHAR * 256),
            ("uTimeoutOrVersion", wintypes.UINT),
            ("szInfoTitle", wintypes.WCHAR * 64),
            ("dwInfoFlags", wintypes.DWORD),
            ("guidItem", GUID),
            ("hBalloonIcon", wintypes.HICON),
        ]

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", WNDPROCTYPE),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.DestroyWindow.restype = wintypes.BOOL
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wintypes.UINT
    user32.GetMessageW.argtypes = [
        ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
    ]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]

    user32.LoadImageW.argtypes = [
        wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    user32.LoadIconW.restype = wintypes.HICON
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    user32.DestroyIcon.restype = wintypes.BOOL

    user32.CreatePopupMenu.argtypes = []
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.SetMenuDefaultItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
    user32.SetMenuDefaultItem.restype = wintypes.BOOL
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.TrackPopupMenu.argtypes = [
        wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wintypes.HWND, wintypes.LPVOID,
    ]
    user32.TrackPopupMenu.restype = wintypes.UINT

    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wintypes.BOOL


def signal_existing_tray_open() -> bool:
    """Wake an already-running LanBridge tray host so it opens or focuses its UI window."""
    if os.name != "nt":
        return False
    try:
        hwnd = user32.FindWindowW(TRAY_CLASS_NAME, None)
        if hwnd:
            user32.PostMessageW(hwnd, WM_SHOW_UI, 0, 0)
            return True
    except Exception:
        pass
    return False


class WindowsSystemTray:
    """Zero-dependency native Win32 System Tray host for LanBridge."""

    def __init__(
        self,
        icon_path: Path,
        on_open_ui: Callable[[], None],
        on_push_clip: Callable[[], None],
        on_toggle_sync: Callable[[], None],
        on_toggle_startup: Callable[[], None],
        on_quit: Callable[[], None],
        get_sync_enabled: Callable[[], bool],
        get_startup_enabled: Callable[[], bool],
        get_tooltip: Callable[[], str],
    ) -> None:
        self._icon_path = icon_path
        self._on_open_ui = on_open_ui
        self._on_push_clip = on_push_clip
        self._on_toggle_sync = on_toggle_sync
        self._on_toggle_startup = on_toggle_startup
        self._on_quit = on_quit
        self._get_sync_enabled = get_sync_enabled
        self._get_startup_enabled = get_startup_enabled
        self._get_tooltip = get_tooltip

        self._hwnd: Optional[wintypes.HWND] = None
        self._hicon: Optional[wintypes.HICON] = None
        self._owns_icon: bool = False
        self._wnd_proc_ref = None
        self._taskbar_created_msg: int = 0
        self._balloon_title: str = ""
        self._balloon_text: str = ""

    def request_show_ui(self) -> None:
        if os.name == "nt" and self._hwnd:
            user32.PostMessageW(self._hwnd, WM_SHOW_UI, 0, 0)

    def request_quit(self) -> None:
        if os.name == "nt" and self._hwnd:
            user32.PostMessageW(self._hwnd, WM_QUIT_APP, 0, 0)

    def refresh_tooltip(self) -> None:
        if os.name == "nt" and self._hwnd:
            user32.PostMessageW(self._hwnd, WM_REFRESH_TIP, 0, 0)

    def notify_balloon(self, title: str, text: str) -> None:
        self._balloon_title = title[:60]
        self._balloon_text = text[:240]
        if os.name == "nt" and self._hwnd:
            user32.PostMessageW(self._hwnd, WM_SHOW_BALLOON, 0, 0)

    def _load_tray_icon(self) -> None:
        if self._icon_path.is_file():
            h = user32.LoadImageW(None, str(self._icon_path), IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            if h:
                self._hicon = h
                self._owns_icon = True
                return
        self._hicon = user32.LoadIconW(None, ctypes.cast(IDI_APPLICATION, wintypes.LPCWSTR))
        self._owns_icon = False

    def _add_or_modify_icon(self, action: int, show_balloon: bool = False) -> None:
        if not self._hwnd:
            return
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        flags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        if show_balloon:
            flags |= NIF_INFO
        nid.uFlags = flags
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self._hicon
        nid.szTip = self._get_tooltip()[:124]
        if show_balloon:
            nid.szInfoTitle = self._balloon_title[:60]
            nid.szInfo = self._balloon_text[:240]
            nid.dwInfoFlags = NIIF_INFO | NIIF_NOSOUND
        shell32.Shell_NotifyIconW(action, ctypes.byref(nid))

    def _delete_icon(self) -> None:
        if not self._hwnd:
            return
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))

    def _show_context_menu(self) -> None:
        if not self._hwnd:
            return
        hmenu = user32.CreatePopupMenu()
        if not hmenu:
            return
        try:
            user32.AppendMenuW(hmenu, MF_STRING, ID_OPEN_UI, "Open LanBridge")
            user32.SetMenuDefaultItem(hmenu, ID_OPEN_UI, 0)
            user32.AppendMenuW(hmenu, MF_STRING, ID_PUSH_CLIP, "Push Current Ctrl+C to Phone")
            user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)

            sync_flags = MF_STRING | (MF_CHECKED if self._get_sync_enabled() else 0)
            user32.AppendMenuW(hmenu, sync_flags, ID_TOGGLE_SYNC, "Auto-Sync PC Ctrl+C → Phone")

            startup_flags = MF_STRING | (MF_CHECKED if self._get_startup_enabled() else 0)
            user32.AppendMenuW(hmenu, startup_flags, ID_TOGGLE_STARTUP, "Start with Windows (Silent Tray)")

            user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(hmenu, MF_STRING, ID_QUIT, "Quit LanBridge (Stop Sync)")

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self._hwnd)
            cmd = user32.TrackPopupMenu(
                hmenu,
                TPM_LEFTALIGN | TPM_BOTTOMALIGN | TPM_RIGHTBUTTON | TPM_RETURNCMD,
                pt.x,
                pt.y,
                0,
                self._hwnd,
                None,
            )
            user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
        finally:
            user32.DestroyMenu(hmenu)

        if cmd == ID_OPEN_UI:
            self._on_open_ui()
        elif cmd == ID_PUSH_CLIP:
            self._on_push_clip()
        elif cmd == ID_TOGGLE_SYNC:
            self._on_toggle_sync()
        elif cmd == ID_TOGGLE_STARTUP:
            self._on_toggle_startup()
        elif cmd == ID_QUIT:
            self._shutdown()

    def _shutdown(self) -> None:
        try:
            self._on_quit()
        except Exception:
            pass
        if self._hwnd:
            user32.DestroyWindow(self._hwnd)

    def run_forever(self, on_ready: Optional[Callable[[], None]] = None) -> None:
        if os.name != "nt":
            return
        hinstance = kernel32.GetModuleHandleW(None)
        self._taskbar_created_msg = user32.RegisterWindowMessageW("TaskbarCreated")
        self._load_tray_icon()

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == self._taskbar_created_msg and self._taskbar_created_msg:
                self._add_or_modify_icon(NIM_ADD, show_balloon=False)
                return 0
            if msg == WM_TRAYICON:
                ev = lparam & 0xFFFF
                if ev in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                    self._on_open_ui()
                elif ev in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_context_menu()
                return 0
            if msg == WM_SHOW_UI:
                self._on_open_ui()
                return 0
            if msg == WM_SHOW_BALLOON:
                self._add_or_modify_icon(NIM_MODIFY, show_balloon=True)
                return 0
            if msg == WM_REFRESH_TIP:
                self._add_or_modify_icon(NIM_MODIFY, show_balloon=False)
                return 0
            if msg in (WM_QUIT_APP, WM_CLOSE, WM_ENDSESSION):
                self._shutdown()
                return 0
            if msg == WM_QUERYENDSESSION:
                return 1
            if msg == WM_DESTROY:
                self._delete_icon()
                if self._hicon and self._owns_icon:
                    user32.DestroyIcon(self._hicon)
                    self._hicon = None
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc_ref = WNDPROCTYPE(wnd_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wnd_proc_ref
        wc.hInstance = hinstance
        wc.lpszClassName = TRAY_CLASS_NAME
        user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(
            0, TRAY_CLASS_NAME, TRAY_CLASS_NAME, 0,
            0, 0, 0, 0, None, None, hinstance, None,
        )
        if not hwnd:
            return
        self._hwnd = hwnd
        self._add_or_modify_icon(NIM_ADD, show_balloon=False)

        if on_ready:
            on_ready()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
