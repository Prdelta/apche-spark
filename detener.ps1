# Detiene Master, Worker y Executors de Spark en esta PC.
# Uso: .\detener.ps1
$procesos = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -match 'org\.apache\.spark\.(deploy\.(master\.Master|worker\.Worker)|executor\.CoarseGrainedExecutorBackend)'
}

if (-not $procesos) {
    Write-Host "No hay procesos Master/Worker/Executor de Spark en esta PC." -ForegroundColor DarkGray
    return
}

foreach ($p in $procesos) {
    Write-Host "Deteniendo PID $($p.ProcessId) ($($p.Name))" -ForegroundColor Yellow
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Write-Host "Procesos de Spark detenidos." -ForegroundColor Green
