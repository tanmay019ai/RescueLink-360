@echo off
cd /d "%~dp0"
set PY=env\Scripts\python.exe
%PY% local.py || exit /b 1
%PY% seed.py || exit /b 1
echo RescueLink 360 http://127.0.0.1:8360
%PY% -m uvicorn main:app --host 127.0.0.1 --port 8360
