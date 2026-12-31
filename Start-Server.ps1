# Démarre l'application PIQ WMS v2 dans cette fenêtre (Ctrl+C pour arrêter)
param(
    [int]$Port = 8000,
    [switch]$Reload
)

Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }

& $python scripts\seed_operators_with_passwords.py
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Preparation impossible. Installer les outils : pip install -r requirements.txt' -ForegroundColor Red
    exit 1
}

$options = @('-m', 'uvicorn', 'src.presentation.api.main:app', '--host', '127.0.0.1', '--port', $Port)
if ($Reload) { $options += '--reload' }

Write-Host "Application : http://127.0.0.1:$Port" -ForegroundColor Cyan
& $python @options