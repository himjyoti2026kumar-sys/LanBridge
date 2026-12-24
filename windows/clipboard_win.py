import ctypes
from ctypes import wintypes
import hashlib
import io
import os
import threading
import time
from typing import Callable, Optional

from PIL import Image

CF_DIB = 8
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
WM_CLIPBOARDUPDATE = 0x031D
WM_DESTROY = 0x0002
HWND_MESSAGE = wintypes.HWND(-3)

if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROCTYPE = ctypes.WINFUNCTYPE(
        LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )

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

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    user32.DefWindowProcW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    ]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.AddClipboardFormatListener.argtypes = [wintypes.HWND]
    user32.AddClipboardFormatListener.restype = wintypes.BOOL
    user32.RemoveClipboardFormatListener.argtypes = [wintypes.HWND]
    user32.RemoveClipboardFormatListener.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [
        ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
    ]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostMessageW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    ]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.DestroyWindow.argtypes = [wintypes.HWND]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def _open_clipboard_retry(retries: int = 8, delay: float = 0.04) -> bool:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(delay)
    return False


class WindowsClipboardManager:
    """Thread-safe Windows clipboard reader/writer + event-driven monitor."""

    def __init__(self, on_local_text: Callable[[str], None]) -> None:
        self._on_local_text = on_local_text
        self._lock = threading.Lock()
        self._ignore_hash: str = ""
        self._ignore_until: float = 0.0
        self._last_sent_hash: str = ""
        self._hwnd: Optional[wintypes.HWND] = None
        self._thread: Optional[threading.Thread] = None
        self._wnd_proc_ref = None

    def get_text(self) -> Optional[str]:
        if os.name != "nt":
            return None
        with self._lock:
            if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
                return None
            if not _open_clipboard_retry():
                return None
            try:
                handle = user32.GetClipboardData(CF_UNICODETEXT)
                if not handle:
                    return None
                ptr = kernel32.GlobalLock(handle)
                if not ptr:
                    return None
                try:
                    return ctypes.wstring_at(ptr)
                finally:
                    kernel32.GlobalUnlock(handle)
            finally:
                user32.CloseClipboard()

    def set_text(self, text: str) -> bool:
        if os.name != "nt":
            return False
        raw = text.encode("utf-16-le") + b"\x00\x00"
        with self._lock:
            self._ignore_hash = _sha256_text(text)
            self._ignore_until = time.time() + 1.8
            if not _open_clipboard_retry():
                return False
            try:
                user32.EmptyClipboard()
                hglobal = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
                if not hglobal:
                    return False
                ptr = kernel32.GlobalLock(hglobal)
                if not ptr:
                    kernel32.GlobalFree(hglobal)
                    return False
                try:
                    ctypes.memmove(ptr, raw, len(raw))
                finally:
                    kernel32.GlobalUnlock(hglobal)
                if not user32.SetClipboardData(CF_UNICODETEXT, hglobal):
                    kernel32.GlobalFree(hglobal)
                    return False
                return True
            finally:
                user32.CloseClipboard()

    def set_image_bytes(self, image_bytes: bytes) -> bool:
        """Convert PNG/JPEG/WebP bytes to CF_DIB and place on Windows Ctrl+V clipboard."""
        if os.name != "nt":
            return False
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="BMP")
            dib_data = buf.getvalue()[14:]  # strip 14-byte BITMAPFILEHEADER

        with self._lock:
            self._ignore_until = time.time() + 1.5
            if not _open_clipboard_retry():
                return False
            try:
                user32.EmptyClipboard()
                hglobal = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib_data))
                if not hglobal:
                    return False
                ptr = kernel32.GlobalLock(hglobal)
                if not ptr:
                    kernel32.GlobalFree(hglobal)
                    return False
                try:
                    ctypes.memmove(ptr, dib_data, len(dib_data))
                finally:
                    kernel32.GlobalUnlock(hglobal)
                if not user32.SetClipboardData(CF_DIB, hglobal):
                    kernel32.GlobalFree(hglobal)
                    return False
                return True
            finally:
                user32.CloseClipboard()

    def start(self) -> None:
        if os.name != "nt" or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._message_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if os.name == "nt" and self._hwnd:
            try:
                user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)
            except Exception:
                pass

    def _message_loop(self) -> None:
        class_name = f"HIM_LanBridge_ClipWatch_{int(time.time() * 1000)}"
        hinstance = kernel32.GetModuleHandleW(None)

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_CLIPBOARDUPDATE:
                self._handle_update()
                return 0
            if msg == WM_DESTROY:
                user32.RemoveClipboardFormatListener(hwnd)
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc_ref = WNDPROCTYPE(wnd_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wnd_proc_ref
        wc.hInstance = hinstance
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(
            0, class_name, "LanBridgeClip", 0,
            0, 0, 0, 0, HWND_MESSAGE, None, hinstance, None
        )
        if not hwnd:
            return
        self._hwnd = hwnd
        user32.AddClipboardFormatListener(hwnd)

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _handle_update(self) -> None:
        text = self.get_text()
        if not text or not text.strip():
            return
        if len(text.encode("utf-8", errors="ignore")) > 512 * 1024:
            return
        digest = _sha256_text(text)
        now = time.time()
        with self._lock:
            if digest == self._ignore_hash and now < self._ignore_until:
                return
            if digest == self._last_sent_hash and now < self._ignore_until:
                return
            self._last_sent_hash = digest
        try:
            self._on_local_text(text)
        except Exception:
            pass
