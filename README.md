<p align="center">
  <img src="windows/assets/logo.png" alt="LanBridge Logo" width="108" />
</p>

<h1 align="center">LanBridge v1.1 — HIM Production</h1>

<p align="center">
  Encrypted, zero-cloud local Wi-Fi <strong>PC ↔ Mobile Clipboard Sync</strong> (with Text-Only Mode), lossless file transfer, and <strong>Snap Whiteboard → PC Ctrl+V</strong>.
</p>

---

## Features

- **Instant PC ↔ Mobile Text & Clipboard Sync:** Press `Ctrl+C` on Windows (or push from the desktop box with `Ctrl+Enter`) to send text, links, OTPs, and snippets straight to your Android clipboard and a heads-up notification with **Copy Again** and **Open Link** buttons.
- **Offline Text Queue + Pull PC Text:** Copies made while your phone is offline are queued and delivered on reconnect, or pulled anytime with **Pull PC Text** (`GET /api/clipboard`).
- **Text-Only Mode Toggle:** Switch on **Text-Only Mode** on Windows and Android for a lightweight text-only bridge, or toggle it off anytime for camera snaps and lossless files.
- **Snap Whiteboard / Notes → PC `Ctrl+V`:** Powered by Google ML Kit Document Scanner on Android — straightens pages on-device and loads them directly onto the Windows `CF_DIB` clipboard.
- **100% Local & Pinned TLS:** Self-signed TLS certificate generated locally on Windows and pinned by exact `SHA-256` fingerprint via the pairing QR code.

---

## Automated GitHub Releases (Upgradable)

Pushing to `main` or creating a version tag (`v1.1.0`, `v1.2.0`, etc.) automatically builds:

- **`LanBridge-Setup.exe`** — In-place upgradable Inno Setup 6 Windows installer (automatically closes any running `LanBridge.exe` during upgrades while preserving pairing and downloads).
- **`LanBridge-Windows-Portable.zip`** — Portable Windows bundle with `UninstallLanBridge.exe`.
- **`LanBridge-Android.apk`** — Signed release APK with auto-incrementing `versionCode`. Set `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, and `ANDROID_KEY_PASSWORD` under **Settings → Secrets and variables → Actions** for permanent in-place Android upgrades.

---

## Build & Run Locally on Windows

1. Install **Python 3.10+** (check *"Add Python to PATH"*).
2. Open the `windows/` folder and double-click:
   - **`build_exe.bat`** — compiles and immediately launches `dist\LanBridge\LanBridge.exe` for testing.
   - **`install_app.bat`** — compiles and installs permanently into **Start Menu → All Apps**.
   - **`run_dev.bat`** — runs directly via Python without compiling.
3. Allow **Private networks** when Windows Defender Firewall prompts on port `53318`.

---

## License

MIT © HIM Production
