@echo off
setlocal
cd /d "%~dp0"
if exist "private\theme\" (
    python -B -m client --demo --theme private\theme
) else (
    python -B -m client --demo
)
if errorlevel 1 pause
