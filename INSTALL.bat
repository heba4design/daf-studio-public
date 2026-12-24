@echo off
rem Daf Studio - installer. Double-click this file.
cd /d "%~dp0"
if not exist "%~dp0installer\install.ps1" goto notextracted
if not exist "%~dp0app\server.py" goto notextracted
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0installer\install.ps1"
exit /b 0

:notextracted
echo.
echo   Please extract the ZIP file first:
echo   right-click DafStudio.zip, choose "Extract All", then open the new folder
echo   and double-click INSTALL.bat there.
echo.
pause
exit /b 1
