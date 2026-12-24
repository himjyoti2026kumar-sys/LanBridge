import datetime
import hashlib
import ipaddress
import json
import secrets
import socket
from pathlib import Path
from typing import Any, Dict

import segno
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

DATA_DIR = Path.home() / ".him_lanbridge"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CONFIG_PATH = DATA_DIR / "config.json"
CERT_PATH = DATA_DIR / "lanbridge_cert.pem"
KEY_PATH = DATA_DIR / "lanbridge_key.pem"
LAN_PORT = 53318
APP_VERSION = "2.0.0"


def get_primary_lan_ip() -> str:
    """Detect active LAN/hotspot IPv4 address without sending external traffic."""
    for target in (("10.255.255.255", 1), ("192.168.1.1", 80), ("8.8.8.8", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.2)
                s.connect(target)
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except Exception:
            continue
    try:
        host_ips = socket.gethostbyname_ex(socket.gethostname())[2]
        for ip in host_ips:
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


def default_download_dir() -> Path:
    d = Path.home() / "Downloads" / "LanBridge"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_config() -> Dict[str, Any]:
    cfg: Dict[str, Any] = {
        "device_name": socket.gethostname() or "Windows PC",
        "token": secrets.token_urlsafe(24),
        "port": LAN_PORT,
        "download_dir": str(default_download_dir()),
        "auto_sync_pc_to_phone": True,
        "text_only_mode": False,
        "auto_paste_snaps": True,
        "minimize_to_tray": True,
        "start_with_windows": False,
        "show_intro": True,
        "intro_sound": True,
    }
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg.update(saved)
        except Exception:
            pass
    save_config(cfg)
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def regenerate_token() -> str:
    cfg = load_config()
    cfg["token"] = secrets.token_urlsafe(24)
    save_config(cfg)
    return cfg["token"]


def ensure_tls_cert() -> tuple[Path, Path, str]:
    """Ensure local self-signed TLS cert exists and return (cert_path, key_path, sha256_hex)."""
    if not (CERT_PATH.is_file() and KEY_PATH.is_file()):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "HIM Production"),
            x509.NameAttribute(NameOID.COMMON_NAME, "LanBridge Local Server"),
        ])

        san_entries = [
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
        ]
        lan_ip = get_primary_lan_ip()
        try:
            if lan_ip != "127.0.0.1":
                san_entries.append(x509.IPAddress(ipaddress.ip_address(lan_ip)))
        except ValueError:
            pass

        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
            .sign(key, hashes.SHA256())
        )

        KEY_PATH.write_bytes(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    cert_obj = x509.load_pem_x509_certificate(CERT_PATH.read_bytes())
    der_bytes = cert_obj.public_bytes(serialization.Encoding.DER)
    fingerprint = hashlib.sha256(der_bytes).hexdigest()
    return CERT_PATH, KEY_PATH, fingerprint


def build_pairing_payload(cfg: Dict[str, Any], cert_sha256: str) -> Dict[str, Any]:
    return {
        "v": 1,
        "app": "HIM-LanBridge",
        "name": cfg.get("device_name", "Windows PC"),
        "ip": get_primary_lan_ip(),
        "port": int(cfg.get("port", LAN_PORT)),
        "token": cfg["token"],
        "sha256": cert_sha256,
    }


def make_qr_data_uri(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"))
    qr = segno.make(raw, error="m")
    return qr.svg_data_uri(scale=6, border=2, dark="#121212", light="#ffffff")
