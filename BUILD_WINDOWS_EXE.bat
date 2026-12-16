@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo The build environment is missing. See README.md.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --name Expenses_Tracker --add-data "templates:templates" --add-data "static:static" --collect-all flask --collect-all jinja2 --collect-all werkzeug --distpath . --workpath build_temp --specpath build_temp app.py
if errorlevel 1 goto failed

echo.
echo Expenses_Tracker.exe was created in this folder.
pause
exit /b 0

:failed
echo.
echo Build did not finish. Check the messages above.
pause
exit /b 1

