@echo off
setlocal
title DevDesk — Local Developer Workspace
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [DevDesk] Python 3.11+ was not found in PATH.
  echo Please install Python from https://www.python.org/ and try again.
  pause
  exit /b 1
)

python -m backend %*
if errorlevel 1 (
  echo.
  echo [DevDesk] Server exited with an error.
  pause
)
endlocal
