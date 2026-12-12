@echo off
chcp 65001 >nul
cd /d %~dp0
rem Build a single-file Windows executable: dist\iOSSpeaker.exe
py -m pip install --upgrade pyinstaller
py -m pip install -r requirements.txt
py make_icon.py
py -m PyInstaller --onefile --windowed --name iOSSpeaker --icon icon.ico ^
  --collect-all pyaudiowpatch --collect-all webview app.py
echo.
echo Done: dist\iOSSpeaker.exe
pause
