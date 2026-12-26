@echo off
setlocal
title Ghostlight
set "HERE=%~dp0"
call "%HERE%app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%HERE%app"
start "" "%HERE%runtime\venv\Scripts\pythonw.exe" -m ghostlight start
