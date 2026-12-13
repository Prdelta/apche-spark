# PC 1: ejecuta el analisis en el cluster. Toda la configuracion sale de .env.
. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$sparkSubmit = Join-Path $env:SPARK_HOME 'bin\spark-submit.cmd'
if (-not (Test-Path $sparkSubmit)) { throw "No se encontro spark-submit.cmd en SPARK_HOME=$($env:SPARK_HOME)" }

$master = if ($env:SPARK_MASTER_URL) { $env:SPARK_MASTER_URL } else { "spark://$($env:SPARK_MASTER_IP):$($env:SPARK_MASTER_PORT)" }
$driver = if ($env:SPARK_DRIVER_HOST) { $env:SPARK_DRIVER_HOST } else { $env:SPARK_MASTER_IP }

$script = $env:SCRIPT_PATH
if (-not [System.IO.Path]::IsPathRooted($script)) { $script = Join-Path $PSScriptRoot $script }
if (-not (Test-Path $script)) { throw "No se encontro el script: $script" }

# Mostrar configuracion de workers
$ipsWorkers = @()
foreach ($valor in (($env:SPARK_WORKER_IPS, $env:SPARK_WORKER_IP) -join ',' -split ',')) {
    $candidato = $valor.Trim()
    if ($candidato -and -not $candidato.Contains('<')) { $ipsWorkers += $candidato }
}
$ipsWorkers = $ipsWorkers | Select-Object -Unique

Write-Host "`n=== EJECUTAR ===" -ForegroundColor Cyan
Write-Host "Master       : $master"
Write-Host "Driver host  : $driver"
Write-Host "Script       : $script"
Write-Host "Workers      : $($ipsWorkers -join ', ')"
Write-Host "Cores max    : $($env:SPARK_CORES_MAX)  Particiones: $($env:PARTICIONES)"
Write-Host "Driver UI    : http://$driver`:$($env:SPARK_DRIVER_UI_PORT) (mientras corre)`n"

& $sparkSubmit `
    --master $master `
    --deploy-mode $env:SPARK_DEPLOY_MODE `
    --conf "spark.driver.host=$driver" `
    --conf "spark.driver.port=$($env:SPARK_DRIVER_PORT)" `
    --conf "spark.blockManager.port=$($env:SPARK_BLOCKMANAGER_PORT)" `
    --conf "spark.cores.max=$($env:SPARK_CORES_MAX)" `
    --conf "spark.executor.memory=$($env:SPARK_EXECUTOR_MEMORY)" `
    $script
