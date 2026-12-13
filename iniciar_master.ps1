# PC 1: inicia el Master. Toda la configuracion sale de .env.
. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$sparkClass = Join-Path $env:SPARK_HOME 'bin\spark-class.cmd'
if (-not (Test-Path $sparkClass)) { throw "No se encontro spark-class.cmd en SPARK_HOME=$($env:SPARK_HOME)" }

$ip = if ($env:SPARK_LOCAL_IP) { $env:SPARK_LOCAL_IP } else { $env:SPARK_MASTER_IP }
$env:SPARK_LOCAL_IP = $ip

Write-Host "`n=== MASTER ===" -ForegroundColor Cyan
Write-Host "URL : spark://$ip`:$($env:SPARK_MASTER_PORT)"
Write-Host "UI  : http://$ip`:$($env:SPARK_MASTER_WEBUI_PORT)"

# Mostrar lista de workers configurados
$ipsWorkers = @()
foreach ($valor in (($env:SPARK_WORKER_IPS, $env:SPARK_WORKER_IP) -join ',' -split ',')) {
    $candidato = $valor.Trim()
    if ($candidato -and -not $candidato.Contains('<')) { $ipsWorkers += $candidato }
}
$ipsWorkers = $ipsWorkers | Select-Object -Unique
if ($ipsWorkers) {
    Write-Host "Workers ($($ipsWorkers.Count)) : $($ipsWorkers -join ', ')"
}
Write-Host "Cores max : $($env:SPARK_CORES_MAX)  Particiones: $($env:PARTICIONES)"
Write-Host "Dejar esta consola abierta.`n"

& $sparkClass org.apache.spark.deploy.master.Master `
    --host $ip `
    --port $env:SPARK_MASTER_PORT `
    --webui-port $env:SPARK_MASTER_WEBUI_PORT
