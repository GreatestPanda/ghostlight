@echo off
title Ghostlight, a made-up life
call "%~dp0app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%~dp0app"
echo   Opening a made-up life, at http://localhost:8420
start "" "%~dp0runtime\venv\Scripts\pythonw.exe" -m ghostlight try
