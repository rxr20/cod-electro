@echo off
setlocal
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "PORT=8099"

python server.py prepare
if errorlevel 1 goto failed

if not exist "%VENV_PY%" (
  echo ERROR: Project virtual environment was not created.
  goto failed
)

start "Electricity status server" /min "%VENV_PY%" "%~dp0server.py" serve
timeout /t 2 /nobreak >nul
call "%VENV_PY%" "%~dp0cron.py"
if errorlevel 1 goto failed

start "" "http://127.0.0.1:%PORT%/"
echo.
echo The status server is running at http://127.0.0.1:%PORT%/
echo To refresh the forecast later without restarting the server, run cron.py again.
exit /b 0

:failed
echo.
echo Startup failed. See the error above.
pause
exit /b 1
