@echo off
REM Harmony in Habitat MIS: rebuild the dashboard from the database and the quarterly trackers, then open it.
cd /d "%~dp0"
set "PY=%USERPROFILE%\anaconda3\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" scripts\build_mis.py
if errorlevel 1 (
  echo.
  echo The update did not finish. Read the message above, fix it, and run this again.
  pause
  exit /b 1
)
start "" "%~dp0index.html"
