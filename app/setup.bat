@echo off
rem Makes Ghostlight's own copy of Python, once, from the files in app\packages.
rem When they aren't there yet, it fetches them from pypi.org first, and checks each one against its fingerprint.
setlocal
set "ROOT=%~dp0.."
set "VENV=%ROOT%\runtime\venv"
if not exist "%VENV%\ready.txt" goto make
fc /b "%~dp0requirements.txt" "%VENV%\ready.txt" >nul 2>&1
if %errorlevel%==0 exit /b 0
:make
echo.
echo   Setting Ghostlight up. This happens once and takes a minute or two.
echo.
set "BASE="
py -3.13 -c "import sys" >nul 2>&1
if %errorlevel%==0 set "BASE=py -3.13"
if defined BASE goto found
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 13))" >nul 2>&1
if %errorlevel%==0 set "BASE=python"
if defined BASE goto found
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set BASE="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if defined BASE goto found
if exist "%ProgramFiles%\Python313\python.exe" set BASE="%ProgramFiles%\Python313\python.exe"
if not defined BASE goto nopython
:found
%BASE% -c "import struct, sys; sys.exit(struct.calcsize('P') != 8)"
if not %errorlevel%==0 goto nopython
%BASE% -m venv --clear "%VENV%"
if not %errorlevel%==0 goto trouble
set PIP="%VENV%\Scripts\python.exe" -m pip --quiet --disable-pip-version-check
%PIP% install --no-index --find-links "%~dp0packages" --require-hashes -r "%~dp0requirements.txt" >nul 2>&1
if %errorlevel%==0 goto done
echo   Fetching the packages it needs from pypi.org, about 120 MB. They're kept, so it won't need to again.
echo.
%PIP% download --no-deps --only-binary=:all: --require-hashes -r "%~dp0requirements.txt" -d "%~dp0packages"
if not %errorlevel%==0 goto trouble
%PIP% install --no-index --find-links "%~dp0packages" --require-hashes -r "%~dp0requirements.txt"
if not %errorlevel%==0 goto trouble
:done
copy /y "%~dp0requirements.txt" "%VENV%\ready.txt" >nul
exit /b 0
:nopython
echo   Ghostlight needs Python 3.13, 64-bit. Get it from python.org, then start this again.
goto wait
:trouble
echo.
echo   The setup stopped. The lines above say why. If Ghostlight is on, stop it first.
:wait
echo.
pause
exit /b 1
