# Redémarre PIQ WMS v2 : arrête seulement le serveur de cette application sur ce port
param([int]$Port = 8000)

$servers = Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -match 'src\.presentation\.api\.main:app' -and $_.CommandLine -match "--port\s+$Port\b" }

foreach ($server in $servers) {
    Write-Host "Arret du serveur (processus $($server.ProcessId))" -ForegroundColor Yellow
    Stop-Process -Id $server.ProcessId -Force -ErrorAction SilentlyContinue
}
if ($servers) { Start-Sleep -Seconds 1 }

& (Join-Path $PSScriptRoot 'Start-Server.ps1') -Port $Port