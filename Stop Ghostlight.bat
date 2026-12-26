@echo off
setlocal
title Ghostlight
set "HERE=%~dp0"
if not exist "%HERE%runtime\venv\Scripts\python.exe" exit /b 0
cd /d "%HERE%app"
"%HERE%runtime\venv\Scripts\python.exe" -m ghostlight stop
timeout /t 2 >nul
