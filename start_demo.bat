@echo off
rem Opens the web demo. Keep this window open while you use it.
cd /d "%~dp0web"
start "" http://localhost:8123
py -m http.server 8123 --bind 127.0.0.1
pause
