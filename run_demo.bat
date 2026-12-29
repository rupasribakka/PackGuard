@echo off
rem PackGuard Review 1 demo: one-time setup, then start the server at http://127.0.0.1:8000
rem Double-click this file. Leave the black window open while you demo; close it to stop.
setlocal
cd /d "%~dp0"
set PYTHONUNBUFFERED=1
echo [%date% %time%] PackGuard demo setup > setup_log.txt
set PY=
where py >nul 2>&1 && set PY=py -3
if not defined PY (where python >nul 2>&1 && set PY=python)
if not defined PY (
  echo PYTHON_NOT_FOUND >> setup_log.txt
  echo Python was not found. Install Python 3.11 or 3.12 from python.org, tick "Add python.exe to PATH", then run this again.
  pause
  exit /b 1
)
%PY% --version >> setup_log.txt 2>&1
if not exist .venv (
  echo Creating virtual environment...
  %PY% -m venv .venv >> setup_log.txt 2>&1
)
call .venv\Scripts\activate.bat
echo Installing packages (first run only, about 1 to 3 minutes)...
python -m pip install --upgrade pip >> setup_log.txt 2>&1
python -m pip install -r requirements-demo.txt >> setup_log.txt 2>&1
if errorlevel 1 (
  echo PIP_FAILED >> setup_log.txt
  echo Package install failed. See setup_log.txt
  pause
  exit /b 1
)
if not exist .env copy .env.example .env >nul
python manage.py migrate >> setup_log.txt 2>&1
python manage.py load_families >> setup_log.txt 2>&1
python manage.py create_demo_users --password "Demo#Review2026" >> setup_log.txt 2>&1
echo SETUP_DONE >> setup_log.txt
echo.
echo PackGuard is running at http://127.0.0.1:8000
echo Log in: analyst@packguard.local / Demo#Review2026  (admin: admin@packguard.local)
echo OTP emails are printed in this window. Close this window to stop the server.
echo.
python manage.py runserver 127.0.0.1:8000
