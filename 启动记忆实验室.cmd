@echo off
setlocal
cd /d "%~dp0"
title Memory 4KB
if /i "%~1"=="--no-browser" (
    python -X utf8 app.py --no-browser
    exit /b
)
python -X utf8 app.py
if errorlevel 1 pause
