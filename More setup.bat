@echo off
title Ghostlight, more setup
call "%~dp0app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%~dp0app"
"%~dp0runtime\venv\Scripts\python.exe" -m ghostlight.extras
