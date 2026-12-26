@echo off
title Ghostlight
if not exist "%~dp0runtime\venv\Scripts\python.exe" exit /b 0
cd /d "%~dp0app"
"%~dp0runtime\venv\Scripts\python.exe" -m ghostlight stop
timeout /t 2 >nul
