import asyncio
import hashlib
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Set

from fastapi import FastAPI, File, Header, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from zeroconf import ServiceInfo, Zeroconf

from clipboard_win import WindowsClipboardManager
from security import (
    APP_VERSION,
    build_pairing_payload,
    ensure_tls_cert,
    get_primary_lan_ip,
    load_config,
    make_qr_data_uri,
    regenerate_token,
    save_config,
)
from startup_win import is_startup_enabled, set_startup_enabled


def resource_base() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


BASE_DIR = resource_base()
UI_DIR = BASE_DIR / "ui"
ASSETS_DIR = BASE_DIR / "assets"

ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str) -> str:
    clean = ILLEGAL_CHARS.sub("_", Path(name).name).strip(" .")
    return clean or f"drop_{int(time.time())}.bin"


def unique_path(folder: Path, filename: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    candidate = folder / filename
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    idx = 1
    while True:
        alt = folder / f"{stem} ({idx}){suffix}"
        if not alt.exists():
            return alt
        idx += 1


class BridgeState:
    def __init__(self) -> None:
        self.cfg = load_config()
        if os.name == "nt":
            self.cfg["start_with_windows"] = is_startup_enabled()
        self.cert_path, self.key_path, self.cert_sha256 = ensure_tls_cert()
        self.lan_loop: Optional[asyncio.AbstractEventLoop] = None
        self.ui_loop: Optional[asyncio.AbstractEventLoop] = None

        self.android_clients: Dict[WebSocket, Dict[str, Any]] = {}
        self.ui_clients: Set[WebSocket] = set()
        self.history: Deque[Dict[str, Any]] = deque(maxlen=80)
        self.shared_files: Dict[str, Path] = {}

        self.pending_pc_text: Optional[Dict[str, Any]] = None
        self.last_pc_text: str = ""
        self.on_request_quit: Optional[Callable[[], None]] = None
        self.on_status_changed: Optional[Callable[[], None]] = None

        self.zeroconf: Optional[Zeroconf] = None
        self.zc_info: Optional[ServiceInfo] = None

        self.clipboard = WindowsClipboardManager(on_local_text=self.on_pc_clipboard_changed)

    def get_download_dir(self) -> Path:
        p = Path(self.cfg.get("download_dir") or (Path.home() / "Downloads" / "LanBridge"))
        p.mkdir(parents=True, exist_ok=True)
        return p

    def start_services(self) -> None:
        self.clipboard.start()
        self._start_mdns()

    def stop_services(self) -> None:
        self.clipboard.stop()
        if self.zeroconf and self.zc_info:
            try:
                self.zeroconf.unregister_service(self.zc_info)
                self.zeroconf.close()
            except Exception:
                pass

    def _start_mdns(self) -> None:
        try:
            lan_ip = get_primary_lan_ip()
            port = int(self.cfg["port"])
            name = self.cfg.get("device_name", "Windows PC")
            self.zeroconf = Zeroconf()
            self.zc_info = ServiceInfo(
                type_="_lanbridge._tcp.local.",
                name=f"{name}._lanbridge._tcp.local.",
                addresses=[socket.inet_aton(lan_ip)],
                port=port,
                properties={
                    b"app": b"HIM-LanBridge",
                    b"v": APP_VERSION.encode("utf-8"),
                    b"name": name.encode("utf-8"),
                    b"sha256": self.cert_sha256.encode("utf-8"),
                },
            )
            self.zeroconf.register_service(self.zc_info)
        except Exception:
            pass

    def add_event(self, item: Dict[str, Any]) -> Dict[str, Any]:
        item.setdefault("id", uuid.uuid4().hex[:10])
        item.setdefault("ts", int(time.time()))
        self.history.appendleft(item)
        self.push_ui_event({"type": "event", "item": item})
        return item

    def push_ui_event(self, payload: Dict[str, Any]) -> None:
        if not self.ui_loop:
            return
        asyncio.run_coroutine_threadsafe(self._broadcast_ui(payload), self.ui_loop)

    async def _broadcast_ui(self, payload: Dict[str, Any]) -> None:
        dead = []
        for ws in list(self.ui_clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.ui_clients.discard(ws)

    def push_android_event(self, payload: Dict[str, Any]) -> bool:
        has_clients = len(self.android_clients) > 0
        if self.lan_loop and has_clients:
            asyncio.run_coroutine_threadsafe(self._broadcast_android(payload), self.lan_loop)
        return has_clients

    async def _broadcast_android(self, payload: Dict[str, Any]) -> None:
        dead = []
        for ws in list(self.android_clients.keys()):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.android_clients.pop(ws, None)
        if dead:
            self.push_ui_event({"type": "devices", "devices": self.connected_devices()})

    def connected_devices(self) -> List[Dict[str, Any]]:
        return list(self.android_clients.values())

    def send_text_to_phones(
        self,
        text: str,
        source_label: str = "PC Ctrl+C",
        update_pc_clip: bool = False,
    ) -> Dict[str, Any]:
        clean = text.strip()
        if not clean:
            return {"ok": False, "delivered": False, "queued": False}
        self.last_pc_text = clean
        if update_pc_clip:
            self.clipboard.set_text(clean)

        payload = {
            "type": "clip_text",
            "text": clean,
            "from": self.cfg.get("device_name", "Windows PC"),
            "ts": int(time.time()),
        }
        delivered = self.push_android_event(payload)
        if not delivered:
            self.pending_pc_text = payload
        else:
            self.pending_pc_text = None

        self.add_event({
            "kind": "clip_out",
            "direction": "pc_to_phone",
            "preview": clean[:320],
            "full_text": clean,
            "delivered": delivered,
            "device": (
                f"{source_label} → {len(self.android_clients)} phone(s)"
                if delivered
                else f"{source_label} · Queued for phone"
            ),
        })
        return {"ok": True, "delivered": delivered, "queued": not delivered}

    def on_pc_clipboard_changed(self, text: str) -> None:
        self.last_pc_text = text
        if not bool(self.cfg.get("auto_sync_pc_to_phone", True)):
            return
        self.send_text_to_phones(text, source_label="Auto Ctrl+C", update_pc_clip=False)

    def _notify_status_changed(self) -> None:
        if self.on_status_changed:
            try:
                self.on_status_changed()
            except Exception:
                pass

    def toggle_auto_sync(self) -> bool:
        new_val = not bool(self.cfg.get("auto_sync_pc_to_phone", True))
        self.cfg["auto_sync_pc_to_phone"] = new_val
        save_config(self.cfg)
        self._notify_status_changed()
        self.push_ui_event({"type": "settings", "snapshot": self.status_snapshot()})
        return new_val

    def toggle_startup(self) -> bool:
        target = not is_startup_enabled()
        actual = set_startup_enabled(target)
        self.cfg["start_with_windows"] = actual
        save_config(self.cfg)
        self.push_ui_event({"type": "settings", "snapshot": self.status_snapshot()})
        return actual

    def status_snapshot(self) -> Dict[str, Any]:
        pairing = build_pairing_payload(self.cfg, self.cert_sha256)
        startup_val = is_startup_enabled() if os.name == "nt" else bool(self.cfg.get("start_with_windows", False))
        self.cfg["start_with_windows"] = startup_val
        return {
            "version": APP_VERSION,
            "device_name": self.cfg.get("device_name", "Windows PC"),
            "lan_ip": pairing["ip"],
            "port": pairing["port"],
            "token": self.cfg["token"],
            "cert_sha256": self.cert_sha256,
            "qr_data_uri": make_qr_data_uri(pairing),
            "download_dir": str(self.get_download_dir()),
            "auto_sync_pc_to_phone": bool(self.cfg.get("auto_sync_pc_to_phone", True)),
            "text_only_mode": bool(self.cfg.get("text_only_mode", False)),
            "auto_paste_snaps": bool(self.cfg.get("auto_paste_snaps", True)),
            "minimize_to_tray": bool(self.cfg.get("minimize_to_tray", True)),
            "start_with_windows": startup_val,
            "show_intro": bool(self.cfg.get("show_intro", True)),
            "intro_sound": bool(self.cfg.get("intro_sound", True)),
            "has_pending_text": self.pending_pc_text is not None,
            "devices": self.connected_devices(),
            "history": list(self.history),
        }


state = BridgeState()

# ==============================================================================
# 1. LAN HTTPS/WSS APP (0.0.0.0:53318 with local TLS + token authentication)
# ==============================================================================
lan_app = FastAPI(title="LanBridge LAN API")


def _verify_token(token: Optional[str]) -> None:
    if not token or token != state.cfg["token"]:
        raise HTTPException(status_code=401, detail="Invalid LanBridge pairing token")


@lan_app.on_event("startup")
async def _lan_startup() -> None:
    state.lan_loop = asyncio.get_running_loop()


@lan_app.get("/api/health")
async def lan_health() -> Dict[str, Any]:
    return {
        "ok": True,
        "app": "HIM-LanBridge",
        "version": APP_VERSION,
        "name": state.cfg.get("device_name"),
    }


@lan_app.websocket("/ws")
async def lan_websocket(
    ws: WebSocket,
    token: str = Query(""),
    device: str = Query("Android Phone"),
) -> None:
    if token != state.cfg["token"]:
        await ws.close(code=4401)
        return
    await ws.accept()
    dev_info = {
        "id": uuid.uuid4().hex[:8],
        "name": device[:48],
        "ip": ws.client.host if ws.client else "LAN",
        "connected_at": int(time.time()),
    }
    state.android_clients[ws] = dev_info
    state._notify_status_changed()
    state.push_ui_event({"type": "devices", "devices": state.connected_devices()})

    await ws.send_json({
        "type": "welcome",
        "pc_name": state.cfg.get("device_name", "Windows PC"),
        "version": APP_VERSION,
        "ts": int(time.time()),
    })

    if state.pending_pc_text is not None:
        try:
            await ws.send_json(state.pending_pc_text)
            state.pending_pc_text = None
        except Exception:
            pass

    try:
        while True:
            msg = await ws.receive_json()
            mtype = msg.get("type")
            if mtype == "ping":
                await ws.send_json({"type": "pong", "ts": int(time.time())})
            elif mtype == "pull_clip":
                current = state.clipboard.get_text() or state.last_pc_text
                if current and current.strip():
                    await ws.send_json({
                        "type": "clip_text",
                        "text": current,
                        "from": state.cfg.get("device_name", "Windows PC"),
                        "ts": int(time.time()),
                    })
            elif mtype == "clip_text":
                text = str(msg.get("text") or "")
                if text:
                    state.clipboard.set_text(text)
                    state.add_event({
                        "kind": "clip_in",
                        "direction": "phone_to_pc",
                        "preview": text[:320],
                        "full_text": text,
                        "device": dev_info["name"],
                    })
                    await ws.send_json({"type": "ack", "for": "clip_text"})
    except WebSocketDisconnect:
        pass
    finally:
        state.android_clients.pop(ws, None)
        state._notify_status_changed()
        state.push_ui_event({"type": "devices", "devices": state.connected_devices()})


class LanClipBody(BaseModel):
    text: str


@lan_app.get("/api/clipboard")
async def lan_get_clipboard(
    x_auth_token: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    _verify_token(x_auth_token or token)
    text = state.clipboard.get_text() or state.last_pc_text or ""
    return {
        "ok": True,
        "text": text,
        "from": state.cfg.get("device_name", "Windows PC"),
        "ts": int(time.time()),
    }


@lan_app.post("/api/clipboard")
async def lan_post_clipboard(
    body: LanClipBody,
    x_auth_token: Optional[str] = Header(default=None),
    x_device_name: str = Header(default="Android Phone"),
) -> Dict[str, Any]:
    _verify_token(x_auth_token)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty clipboard text")
    state.clipboard.set_text(text)
    state.add_event({
        "kind": "clip_in",
        "direction": "phone_to_pc",
        "preview": text[:320],
        "full_text": text,
        "device": x_device_name[:48],
    })
    return {"ok": True}


@lan_app.post("/api/upload")
async def lan_upload(
    file: UploadFile = File(...),
    x_auth_token: Optional[str] = Header(default=None),
    x_device_name: str = Header(default="Android Phone"),
    x_paste_clipboard: str = Header(default="0"),
    x_expected_sha256: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _verify_token(x_auth_token)
    safe_name = sanitize_filename(file.filename or "snap.jpg")
    dest = unique_path(state.get_download_dir(), safe_name)

    hasher = hashlib.sha256()
    total_bytes = 0
    raw_for_clip = bytearray()
    wants_clip = (x_paste_clipboard == "1") and bool(state.cfg.get("auto_paste_snaps", True))

    with open(dest, "wb") as out:
        while True:
            chunk = await file.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            hasher.update(chunk)
            total_bytes += len(chunk)
            if wants_clip and len(raw_for_clip) < 25 * 1024 * 1024:
                raw_for_clip.extend(chunk)

    actual_sha = hasher.hexdigest()
    if x_expected_sha256 and actual_sha.lower() != x_expected_sha256.lower():
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="SHA-256 checksum mismatch")

    pasted = False
    if wants_clip and raw_for_clip:
        try:
            pasted = state.clipboard.set_image_bytes(bytes(raw_for_clip))
        except Exception:
            pasted = False

    file_id = uuid.uuid4().hex[:10]
    state.shared_files[file_id] = dest

    is_image = dest.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    state.add_event({
        "kind": "camera_snap" if x_paste_clipboard == "1" else "file_in",
        "direction": "phone_to_pc",
        "filename": dest.name,
        "path": str(dest),
        "file_id": file_id,
        "size": total_bytes,
        "sha256": actual_sha[:12],
        "is_image": is_image,
        "pasted_to_clipboard": pasted,
        "device": x_device_name[:48],
    })

    return {
        "ok": True,
        "filename": dest.name,
        "size": total_bytes,
        "sha256": actual_sha,
        "pasted_to_clipboard": pasted,
    }


@lan_app.get("/api/files/{file_id}")
async def lan_download_file(
    file_id: str,
    token: str = Query(""),
) -> FileResponse:
    _verify_token(token)
    path = state.shared_files.get(file_id)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="File not available")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


# ==============================================================================
# 2. LOCAL DESKTOP UI APP (127.0.0.1 only, for pywebview child window)
# ==============================================================================
ui_app = FastAPI(title="LanBridge Desktop UI")

if ASSETS_DIR.is_dir():
    ui_app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


@ui_app.on_event("startup")
async def _ui_startup() -> None:
    state.ui_loop = asyncio.get_running_loop()


@ui_app.get("/", response_class=HTMLResponse)
async def ui_index() -> HTMLResponse:
    return HTMLResponse((UI_DIR / "index.html").read_text(encoding="utf-8"))


@ui_app.get("/api/health")
async def ui_health() -> Dict[str, Any]:
    return {"ok": True, "version": APP_VERSION}


@ui_app.get("/api/local/status")
async def ui_status() -> Dict[str, Any]:
    return state.status_snapshot()


class TextPayload(BaseModel):
    text: str


class SettingsPayload(BaseModel):
    auto_sync_pc_to_phone: Optional[bool] = None
    text_only_mode: Optional[bool] = None
    auto_paste_snaps: Optional[bool] = None
    minimize_to_tray: Optional[bool] = None
    start_with_windows: Optional[bool] = None
    download_dir: Optional[str] = None
    show_intro: Optional[bool] = None
    intro_sound: Optional[bool] = None
    device_name: Optional[str] = None


class PathPayload(BaseModel):
    path: str


@ui_app.post("/api/local/send_text")
async def ui_send_text(body: TextPayload) -> Dict[str, Any]:
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")
    return state.send_text_to_phones(text, source_label="Desktop Push", update_pc_clip=True)


@ui_app.post("/api/local/push_current_clipboard")
async def ui_push_current_clipboard() -> Dict[str, Any]:
    text = (state.clipboard.get_text() or "").strip()
    if not text:
        return {"ok": False, "error": "Windows clipboard does not currently hold text."}
    return state.send_text_to_phones(text, source_label="Manual Ctrl+C Push", update_pc_clip=False)


@ui_app.post("/api/local/copy_text")
async def ui_copy_text(body: TextPayload) -> Dict[str, Any]:
    return {"ok": state.clipboard.set_text(body.text)}


@ui_app.post("/api/local/copy_image")
async def ui_copy_image(body: PathPayload) -> Dict[str, Any]:
    p = Path(body.path)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    ok = state.clipboard.set_image_bytes(p.read_bytes())
    return {"ok": ok}


@ui_app.get("/api/local/preview/{file_id}")
async def ui_preview_file(file_id: str) -> FileResponse:
    p = state.shared_files.get(file_id)
    if not p or not p.is_file():
        raise HTTPException(status_code=404, detail="Preview not found")
    return FileResponse(p)


@ui_app.post("/api/local/reveal")
async def ui_reveal(body: PathPayload) -> Dict[str, Any]:
    p = Path(body.path)
    if os.name == "nt":
        if p.is_file():
            subprocess.Popen(["explorer", "/select,", str(p)])
        elif p.is_dir():
            subprocess.Popen(["explorer", str(p)])
    return {"ok": True}


@ui_app.post("/api/local/send_file")
async def ui_send_file(file: UploadFile = File(...)) -> Dict[str, Any]:
    safe_name = sanitize_filename(file.filename or "shared_file.bin")
    out_dir = state.get_download_dir() / "Sent"
    dest = unique_path(out_dir, safe_name)
    hasher = hashlib.sha256()
    size = 0
    with open(dest, "wb") as f:
        while True:
            chunk = await file.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            hasher.update(chunk)
            size += len(chunk)

    file_id = uuid.uuid4().hex[:10]
    state.shared_files[file_id] = dest
    sha = hasher.hexdigest()

    state.push_android_event({
        "type": "file_offer",
        "file_id": file_id,
        "filename": dest.name,
        "size": size,
        "sha256": sha,
        "from": state.cfg.get("device_name", "Windows PC"),
        "ts": int(time.time()),
    })
    state.add_event({
        "kind": "file_out",
        "direction": "pc_to_phone",
        "filename": dest.name,
        "path": str(dest),
        "file_id": file_id,
        "size": size,
        "sha256": sha[:12],
        "device": "Sent to Phone",
    })
    return {"ok": True, "filename": dest.name, "size": size}


@ui_app.post("/api/local/regenerate_token")
async def ui_regen_token() -> JSONResponse:
    state.cfg["token"] = regenerate_token()
    for ws in list(state.android_clients.keys()):
        if state.lan_loop:
            asyncio.run_coroutine_threadsafe(ws.close(code=4401), state.lan_loop)
    return JSONResponse(state.status_snapshot())


@ui_app.post("/api/local/settings")
async def ui_update_settings(body: SettingsPayload) -> Dict[str, Any]:
    if body.auto_sync_pc_to_phone is not None:
        state.cfg["auto_sync_pc_to_phone"] = body.auto_sync_pc_to_phone
    if body.text_only_mode is not None:
        state.cfg["text_only_mode"] = body.text_only_mode
    if body.auto_paste_snaps is not None:
        state.cfg["auto_paste_snaps"] = body.auto_paste_snaps
    if body.minimize_to_tray is not None:
        state.cfg["minimize_to_tray"] = body.minimize_to_tray
    if body.start_with_windows is not None:
        if os.name == "nt":
            state.cfg["start_with_windows"] = set_startup_enabled(body.start_with_windows)
        else:
            state.cfg["start_with_windows"] = body.start_with_windows
    if body.download_dir is not None and body.download_dir.strip():
        chosen = Path(body.download_dir.strip())
        chosen.mkdir(parents=True, exist_ok=True)
        state.cfg["download_dir"] = str(chosen)
    if body.show_intro is not None:
        state.cfg["show_intro"] = body.show_intro
    if body.intro_sound is not None:
        state.cfg["intro_sound"] = body.intro_sound
    if body.device_name is not None and body.device_name.strip():
        state.cfg["device_name"] = body.device_name.strip()[:40]
    save_config(state.cfg)
    state._notify_status_changed()
    return state.status_snapshot()


@ui_app.post("/api/local/clear_history")
async def ui_clear_history() -> Dict[str, Any]:
    state.history.clear()
    return {"ok": True}


@ui_app.post("/api/local/quit")
async def ui_quit_app() -> Dict[str, Any]:
    """Stop LanBridge completely (closes UI, tray icon, and background servers)."""
    if state.on_request_quit:
        state.on_request_quit()
    return {"ok": True}


@ui_app.websocket("/ws/ui")
async def ui_websocket(ws: WebSocket) -> None:
    await ws.accept()
    state.ui_clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        state.ui_clients.discard(ws)
