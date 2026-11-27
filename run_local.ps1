$ErrorActionPreference = "Stop"
$env:DJANGO_SETTINGS_MODULE = "config.settings"
$env:DJANGO_DEMO_MODE = "false"

& ".\.venv\Scripts\python.exe" manage.py check
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& ".\.venv\Scripts\python.exe" manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
