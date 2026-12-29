# PackGuard one-time setup (Windows PowerShell, Python 3.11 64-bit).
# Run from this folder:   powershell -ExecutionPolicy Bypass -File .\setup_project.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .venv)) { py -3.11 -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env from .env.example. Fill in the values." }
New-Item -ItemType Directory -Force engine\artifacts, quarantine, media, research\data, research\outputs | Out-Null

python manage.py migrate
python manage.py load_families
python manage.py test

Write-Host ""
Write-Host "Setup done. Next:"
Write-Host "  python manage.py create_demo_users --password ""Choose#Something1"""
Write-Host "  python manage.py runserver"
