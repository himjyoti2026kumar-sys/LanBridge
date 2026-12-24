@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "APP_NAME=LanBridge"
set "PUBLISHER=HIM Production"
set "APP_VERSION=1.2.0"
set "INSTALL_DIR=%LOCALAPPDATA%\Programs\HIM Production\LanBridge"
set "EXE_PATH=%INSTALL_DIR%\LanBridge.exe"
set "ICON_PATH=%INSTALL_DIR%\_internal\assets\app_icon.ico"

if not exist ".venv" python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

taskkill /f /im LanBridge.exe >nul 2>nul

pyinstaller --noconfirm --clean --onedir --windowed ^
  --name "LanBridge" ^
  --icon "assets\app_icon.ico" ^
  --add-data "ui;ui" ^
  --add-data "assets;assets" ^
  --hidden-import uvicorn.logging ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.lifespan.on ^
  --hidden-import zeroconf._utils.ipaddress ^
  --hidden-import zeroconf._handlers.answers ^
  --hidden-import tray_win ^
  --hidden-import startup_win ^
  desktop_app.py

pyinstaller --noconfirm --clean --onefile --windowed ^
  --name "UninstallLanBridge" ^
  --icon "assets\app_icon.ico" ^
  uninstaller.py

if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%"
mkdir "%INSTALL_DIR%"
xcopy /e /i /y /q "dist\LanBridge\*" "%INSTALL_DIR%\" >nul
copy /y "dist\UninstallLanBridge.exe" "%INSTALL_DIR%\UninstallLanBridge.exe" >nul
if not exist "%ICON_PATH%" set "ICON_PATH=%EXE_PATH%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$W=New-Object -ComObject WScript.Shell;" ^
  "$s1=$W.CreateShortcut((Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\LanBridge.lnk'));" ^
  "$s1.TargetPath='%EXE_PATH%'; $s1.WorkingDirectory='%INSTALL_DIR%'; $s1.IconLocation='%ICON_PATH%,0'; $s1.Save();" ^
  "$s2=$W.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'LanBridge.lnk'));" ^
  "$s2.TargetPath='%EXE_PATH%'; $s2.WorkingDirectory='%INSTALL_DIR%'; $s2.IconLocation='%ICON_PATH%,0'; $s2.Save();"

reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "DisplayName" /t REG_SZ /d "%APP_NAME%" /f >nul
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "Publisher" /t REG_SZ /d "%PUBLISHER%" /f >nul
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "DisplayVersion" /t REG_SZ /d "%APP_VERSION%" /f >nul
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "DisplayIcon" /t REG_SZ /d "%ICON_PATH%" /f >nul
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\HIM_LanBridge" /v "UninstallString" /t REG_SZ /d "\"%INSTALL_DIR%\UninstallLanBridge.exe\"" /f >nul

:: Register in Windows Startup list (launches silently in low-RAM System Tray on PC boot)
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "HIM_LanBridge" /t REG_SZ /d "\"%EXE_PATH%\" --tray" /f >nul

echo.
echo LanBridge v1.2.0 installed to %INSTALL_DIR% and added to Windows Startup (Silent Tray).
pause
