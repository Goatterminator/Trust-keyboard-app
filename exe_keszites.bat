@echo off
REM Trust GXT 833 app - .exe keszitese PyInstallerrel
REM Futtasd a projekt mappajaban, aktivalt virtualis kornyezetben.
python -m pip install --upgrade pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name TrustGXT833 ^
  --hidden-import pystray._win32 ^
  main.py
echo.
echo Kesz: dist\TrustGXT833.exe
pause
