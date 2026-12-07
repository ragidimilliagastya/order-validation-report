$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
}
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Could not install requirements.' }
& ./.venv/Scripts/python.exe -m flask --app app:create_app init-db
if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the database.' }
Write-Host 'Open http://127.0.0.1:5000 and create an account. Press Ctrl+C to stop.'
& ./.venv/Scripts/python.exe app.py
