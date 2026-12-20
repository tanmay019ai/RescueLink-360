@echo off
cd /d "%~dp0"
env\Scripts\python restart_demo.py
if errorlevel 1 pause
