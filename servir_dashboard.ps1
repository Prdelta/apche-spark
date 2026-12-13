# Sirve el dashboard generado por analisis_spark_2pc.py en el puerto del .env.
# Opcional: el HTML es autonomo y tambien se puede abrir con doble clic.
. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$archivo = Join-Path $PSScriptRoot $env:DASHBOARD_ARCHIVO
if (-not (Test-Path $archivo)) {
    Write-Warning "No existe $archivo. Ejecuta primero .\ejecutar.ps1"
}

$puerto = $env:DASHBOARD_PORT
Write-Host "`n=== DASHBOARD ===" -ForegroundColor Cyan
Write-Host "URL : http://localhost:$puerto/$($env:DASHBOARD_ARCHIVO)"
Write-Host "Archivo: $archivo"
Write-Host "Ctrl+C para detener.`n"

& python -m http.server $puerto --directory $PSScriptRoot
