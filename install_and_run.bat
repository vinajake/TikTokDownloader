@echo off
cd /d "%~dp0"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed. Install Python 3.10+ and enable Add Python to PATH.
  pause
  exit /b 1
)
py tiktok_downloader.py
pause
