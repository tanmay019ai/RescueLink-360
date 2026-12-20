@echo off
cd /d "%~dp0"
py -3.12 -m venv env || exit /b 1
env\Scripts\python -m pip install -r requirements.txt || exit /b 1
env\Scripts\python vision.py || exit /b 1
call npm ci --no-audit --no-fund || exit /b 1
set NEXT_TELEMETRY_DISABLED=1
call node_modules\.bin\next.cmd build --webpack || exit /b 1
env\Scripts\python local.py || exit /b 1
env\Scripts\python seed.py
