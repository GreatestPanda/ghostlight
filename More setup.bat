@echo off
setlocal
title Ghostlight, more setup
set "HERE=%~dp0"
call "%HERE%app\setup.bat"
if not %errorlevel%==0 exit /b 1
cd /d "%HERE%app"
"%HERE%runtime\venv\Scripts\python.exe" -m ghostlight.extras
