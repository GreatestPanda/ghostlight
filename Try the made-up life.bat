@echo off
setlocal
title Ghostlight, a made-up life
set "HERE=%~dp0"
call "%HERE%app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%HERE%app"
echo   Opening a made-up life, at http://localhost:8420
start "" "%HERE%runtime\venv\Scripts\pythonw.exe" -m ghostlight try
