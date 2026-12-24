@echo off
rem Daf Studio - starts the site and opens it in the browser. Closing this window stops it.
title Daf Studio
cd /d "%~dp0"
set "DAF_DATA_DIR=%~dp0data"
set "PY=%~dp0data\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo.
  echo   Daf Studio is not installed yet: double-click INSTALL.bat first.
  echo.
  pause
  exit /b 1
)
set "PATH=%~dp0data\venv\Scripts;%~dp0data\ffmpeg\bin;%PATH%"
set "PYTHONIOENCODING=utf-8"
"%PY%" -m app.server %*
if errorlevel 1 pause
