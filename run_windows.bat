@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto check
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto failed
:check
".venv\Scripts\python.exe" -c "import numpy, pypdf" >nul 2>nul
if not errorlevel 1 goto start
echo Installing packages into the ApplyPilot folder. Internet is required once.
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:start
".venv\Scripts\python.exe" -X utf8 launch.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start ApplyPilot. Check the message above and the README.
pause
exit /b 1
