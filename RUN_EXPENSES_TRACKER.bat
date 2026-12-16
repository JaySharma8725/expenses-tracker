@echo off
setlocal
cd /d "%~dp0"

if not exist "Expenses_Tracker.exe" (
  echo Expenses_Tracker.exe is missing from this folder.
  echo See README.md for the source-code setup steps.
  pause
  exit /b 1
)

"Expenses_Tracker.exe"
echo.
echo Expenses Tracker has stopped.
pause

