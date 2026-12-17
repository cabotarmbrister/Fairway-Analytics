@echo off
rem Double-click to launch Fairway Analytics from source (after running setup_dev.ps1).
cd /d "%~dp0.."
start "" ".venv\Scripts\pythonw.exe" main.py
