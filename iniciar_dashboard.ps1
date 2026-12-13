# Dashboard 100% en vivo: consulta Spark y recibe eventos del job.
# Dejar esta consola abierta en PC 1 ANTES de ejecutar el job.
. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$script = Join-Path $PSScriptRoot 'servidor_en_vivo.py'
if (-not (Test-Path $script)) { throw "No se encontro $script" }

$ip = if ($env:SPARK_LOCAL_IP) { $env:SPARK_LOCAL_IP } else { $env:SPARK_MASTER_IP }
Write-Host "`nAbrir en el navegador: http://$ip`:$($env:DASHBOARD_PORT)/dashboard_vivo.html`n" -ForegroundColor Cyan
& python $script
