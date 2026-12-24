<p align="center">
  <img src="windows/assets/logo.png" alt="LanBridge Logo" width="110" />
</p>

<h1 align="center">LanBridge</h1>

<p align="center">
  <a href="https://github.com/himjyoti2026kumar-sys/LanBridge/releases/latest">
    <img src="https://img.shields.io/github/v/release/himjyoti2026kumar-sys/LanBridge?style=for-the-badge&color=e61e25&label=Release" alt="Latest Release" />
  </a>
  <img src="https://img.shields.io/badge/Windows-10%20%2F%2011-181c24?style=for-the-badge&logo=windows&logoColor=white" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/Android-7%E2%80%9316-181c24?style=for-the-badge&logo=android&logoColor=34d399" alt="Android 7-16" />
  <img src="https://img.shields.io/badge/Privacy-100%25%20Local%20TLS-10b981?style=for-the-badge" alt="100% Local TLS" />
  <img src="https://img.shields.io/badge/License-MIT-2c3342?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  <a href="https://github.com/himjyoti2026kumar-sys/LanBridge/releases/latest/download/LanBridge-Setup.exe">
    <img src="https://img.shields.io/badge/Download-Windows%20Installer%20(.exe)-e61e25?style=for-the-badge&logo=windows&logoColor=white" alt="Download Windows Installer" />
  </a>
  &nbsp;
  <a href="https://github.com/himjyoti2026kumar-sys/LanBridge/releases/latest/download/LanBridge-Android.apk">
    <img src="https://img.shields.io/badge/Download-Android%20APK-10b981?style=for-the-badge&logo=android&logoColor=white" alt="Download Android APK" />
  </a>
  &nbsp;
  <a href="https://himjyoti2026kumar-sys.github.io/LanBridge/">
    <img src="https://img.shields.io/badge/Visit-Download%20Website-212630?style=for-the-badge" alt="Download Website" />
  </a>
</p>

---

## Problems It Solves (Fast)

- **Messaging yourself on WhatsApp / Telegram** just to move a link, OTP, password, or code snippet between your PC and Android — gone.
- **Compressed, blurry photos & videos** from chat apps or slow cloud uploads — replaced with direct lossless local Wi-Fi transfers verified by SHA-256.
- **Crooked whiteboard / notebook photos** that take 5 steps to crop, upload, download, and insert — snap once on Android and hit `Ctrl+V` straight into Word, Notion, Discord, or VS Code on Windows.
- **RAM-hungry background apps** — closing the Windows UI completely unloads Edge WebView2 (~100 MB freed) and keeps LanBridge running silently in the System Tray at ~45–55 MB RAM, with built-in **Start with Windows** support.
- **Privacy leaks, logins & paywalls** — zero accounts, zero cloud servers, zero ads, and pinned TLS encryption that never leaves your router or mobile hotspot.
- **Broken clipboard sync on Android 10–16** — works cleanly without root via instant PC→Phone push, offline text queuing, Pull PC Text, Quick Settings Tile, and Android Share Sheet.

---

## What Is LanBridge?

**LanBridge** (by **HIM Production**) is a free, open-source, 100% local Windows ↔ Android bridge over Wi-Fi or mobile hotspot. It gives you instant two-way encrypted clipboard sync (with **Low-RAM System Tray**, **Windows Startup**, and **Text-Only Mode**), lossless raw file transfers, and one-tap **Snap Whiteboard / Notes → Windows `Ctrl+V`** — with zero cloud servers and zero compression.

---

## Screenshots

### Windows Desktop App
<p align="center">
  <img src="screenshots/windows-desktop.png" alt="LanBridge Windows Desktop App" width="100%" />
</p>

### Android Companion, Live Alerts & Quick Settings Tile
<p align="center">
  <img src="screenshots/android-companion.png" alt="LanBridge Android Companion App" width="100%" />
</p>

---

## Why LanBridge?

| Feature | What It Does |
| :--- | :--- |
| **Low-RAM System Tray & PC Startup** | Closing the Windows window unloads the WebView2 UI process completely (~45–55 MB idle RAM) while keeping clipboard sync alive in the System Tray. Optional **Start with Windows (Silent Tray)** launches automatically at sign-in with no popup window. |
| **PC → Phone Instant `Ctrl+C`** | Copy any link, OTP, or snippet on Windows — it lands straight on your Android clipboard with a heads-up alert (**Copy Again** & **Open Link**). Offline phones receive queued text automatically on reconnect. |
| **Snap Whiteboard → PC `Ctrl+V`** | Snap a notebook page or whiteboard on Android. On-device **ML Kit Document Scanner** crops & straightens it and loads it directly onto Windows `Ctrl+V` — paste into Word, Notion, Discord, or VS Code. |
| **Dedicated Text-Only Mode** | Flip **Text-Only Mode** on either device for an ultra-clean, lightweight text & link bridge without file/camera controls. |
| **Lossless File Beam** | Drag & drop raw photos, videos, or PDFs in either direction over Wi-Fi or mobile hotspot with **SHA-256 verification** and zero compression. |
| **Zero Cloud, Pinned TLS** | Windows generates a local self-signed TLS certificate and embeds its `SHA-256` fingerprint in the pairing QR code. Android verifies that exact certificate on every connection. |

---

## How It Works

<p align="center">
  <img src="screenshots/how-it-works.png" alt="How LanBridge Works" width="100%" />
</p>

### Setup in 30 Seconds

1. **Connect both devices** to the same Wi-Fi network (or your phone's mobile hotspot).
2. **Install on Windows:** Run **`LanBridge-Setup.exe`** (keep *"Start LanBridge silently in System Tray when Windows starts"* checked if you want auto-start) and allow **Private networks** (port `53318`) when Windows Firewall prompts.
3. **Install on Android:** Install **`LanBridge-Android.apk`**.
4. **Scan QR Once:** Open LanBridge on Android and tap **Scan PC QR**. You're paired.

### Everyday Ways to Send

| Direction | How to Trigger |
| :--- | :--- |
| **Windows → Android (Text)** | Press **`Ctrl+C`** anywhere on Windows (even when minimized to the System Tray), type in the box + **`Ctrl+Enter`**, or tap **Pull PC Text** on Android. |
| **Android → Windows (Text)** | Tap **Send Clip → PC** in the notification, tap the **Quick Settings Tile**, or use **Share → Send to PC (LanBridge)** from any app. |
| **Android → Windows (Whiteboard / Notes)** | Tap **Snap Whiteboard / Notes → PC Ctrl+V**, take the shot, then press **`Ctrl+V`** on Windows. |
| **Files (Both Ways)** | Drag & drop onto the Windows app, or tap **Send Lossless File** / **Share → LanBridge** on Android. |

---

<details>
<summary><strong>Troubleshooting (Firewall, SmartScreen &amp; Hotspot Tips)</strong></summary>

<br />

- **Phone stays on "Connecting…" or "Offline":** Verify both devices are on the same Wi-Fi/hotspot and Windows Defender Firewall allows **LanBridge** on **Private networks** (TCP port `53318`).
- **Windows SmartScreen prompt:** LanBridge is a free, open-source indie app without a paid EV signing certificate — click **More info → Run anyway** on first install.
- **Switched to a new Wi-Fi network:** Tap **Scan PC QR** once on Android to refresh the PC's local IP.
- **Re-opening after closing to tray:** Click the **LanBridge** icon in the Windows System Tray (bottom-right taskbar chevron `^`), or simply click the Start Menu / Desktop icon again. Right-click the tray icon → **Quit LanBridge** to stop background sync completely.

</details>

<details>
<summary><strong>Build from Source (For Developers)</strong></summary>

<br />

- **Windows (`windows/`):** Install Python 3.10+, then double-click `windows/run_dev.bat` (dev mode) or `windows/build_exe.bat` (builds `LanBridge.exe`).
- **Android (`android/`):** Open `android/` in Android Studio or run `gradle assembleRelease` (JDK 17 + Gradle 8.7).
- **Automated Releases:** Pushing a tag like `v2.0.0` builds `LanBridge-Setup.exe`, `LanBridge-Windows-Portable.zip`, and `LanBridge-Android.apk` automatically via `.github/workflows/`.

</details>

---

<p align="center">
  Built by <strong>HIM Production</strong> · Open-Source under the <a href="LICENSE">MIT License</a>
</p>
