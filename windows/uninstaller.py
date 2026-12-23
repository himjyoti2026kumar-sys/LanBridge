import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

APP_NAME = "LanBridge"
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge"


def remove_app() -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/f", "/im", "LanBridge.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import winreg
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_PATH)
        except OSError:
            pass

        appdata = Path(os.environ.get("APPDATA", ""))
        desktop = Path.home() / "Desktop"
        for lnk in [
            appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "LanBridge.lnk",
            desktop / "LanBridge.lnk",
        ]:
            try:
                lnk.unlink(missing_ok=True)
            except OSError:
                pass

    install_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "HIM Production" / "LanBridge"
    if install_dir.is_dir():
        try:
            shutil.rmtree(install_dir, ignore_errors=True)
        except Exception:
            pass


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    ok = messagebox.askyesno(
        "Uninstall LanBridge — HIM Production",
        "Remove LanBridge and its Windows shortcuts?\n\nYour saved files in Downloads\\LanBridge will NOT be deleted.",
    )
    if not ok:
        sys.exit(0)
    remove_app()
    messagebox.showinfo("LanBridge Uninstalled", "LanBridge has been removed cleanly.")


if __name__ == "__main__":
    main()
