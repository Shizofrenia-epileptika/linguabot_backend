$ErrorActionPreference = "Stop"
$env:DJANGO_SETTINGS_MODULE = "config.demo_settings"
$env:DJANGO_DEMO_MODE = "true"

& ".\.venv\Scripts\python.exe" manage.py setup_demo
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
