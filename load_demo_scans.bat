@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python manage.py load_demo_scans > demo_scans_log.txt 2>&1
echo DONE >> demo_scans_log.txt
