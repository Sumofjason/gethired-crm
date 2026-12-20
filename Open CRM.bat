@echo off
rem Double-click to open the Gethired CRM on Windows. Close this window to stop it.
cd /d "%~dp0"
set PYTHONUTF8=1
py -3 -c "import sys" >nul 2>nul
if %errorlevel%==0 (
  py -3 crm.py serve
  goto end
)
python -c "import sys" >nul 2>nul
if %errorlevel%==0 (
  python crm.py serve
  goto end
)
echo.
echo Python 3 is not installed (or not on your PATH).
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH" during setup, then try again.
echo.
:end
pause
