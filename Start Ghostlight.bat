@echo off
title Ghostlight
call "%~dp0app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%~dp0app"
start "" "%~dp0runtime\venv\Scripts\pythonw.exe" -m ghostlight start
