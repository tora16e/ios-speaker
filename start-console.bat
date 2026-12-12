@echo off
chcp 65001 >nul
cd /d %~dp0
py -m pip install --quiet -r requirements.txt
py sender.py %*
pause
