@echo off
REM Az app inditasa a virtualis kornyezetbol (konzolablak nelkul)
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" main.py
