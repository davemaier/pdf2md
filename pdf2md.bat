@echo off
REM Wrapper script for pdf2md that loads .env automatically
REM This script must stay in the project folder - use symlink to add to PATH
setlocal enabledelayedexpansion

set "PROJECT_DIR=%~dp0"

REM Load .env file
for /f "usebackq tokens=1,2 delims==" %%a in ("%PROJECT_DIR%.env") do (
    set "%%a=%%b"
)

uv run --project "%PROJECT_DIR%" main.py %*
