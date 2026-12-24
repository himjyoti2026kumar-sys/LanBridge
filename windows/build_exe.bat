@echo off
setlocal
cd /d "%~dp0"

echo ==================================================
echo   Building LanBridge v1.2.0 EXE (HIM Production)
echo ==================================================
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.10+ not found on PATH.
    pause
    exit /b 1
)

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

if errorlevel 1 (
    echo Build failed! Check the error above.
    pause
    exit /b 1
)

echo.
echo Built successfully: dist\LanBridge\LanBridge.exe
echo Launching LanBridge.exe for testing...
start "" "dist\LanBridge\LanBridge.exe"
