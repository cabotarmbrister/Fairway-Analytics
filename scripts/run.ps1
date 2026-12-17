# Launch Fairway Analytics from source (Windows PowerShell).
Set-Location (Split-Path $PSScriptRoot -Parent)
& ".\.venv\Scripts\python.exe" main.py
