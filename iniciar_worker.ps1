# Worker Spark: sirve para CUALQUIER PC worker (PC 2, 3 o 4).
# Toda la configuracion sale de .env. La IP de esta maquina se detecta
# automaticamente comparando las interfaces locales con SPARK_WORKER_IPS.
# Uso:  .\iniciar_worker.ps1
#       .\iniciar_worker.ps1 -IP 172.20.214.29   (forzar una IP concreta)
param([string]$IP = "")

. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$sparkClass = Join-Path $env:SPARK_HOME 'bin\spark-class.cmd'
if (-not (Test-Path $sparkClass)) { throw "No se encontro spark-class.cmd en SPARK_HOME=$($env:SPARK_HOME)" }

# El ejecutor debe usar el Python de ESTA maquina, nunca la ruta de la PC 1.
$pythonEjecutor = (Get-Command python -ErrorAction Stop).Source
$env:PYSPARK_PYTHON = $pythonEjecutor
Write-Host "Python ejecutor: $pythonEjecutor"

# --- Deteccion de la IP de este worker ---
$ipsConfiguradas = @()
foreach ($valor in ($env:SPARK_WORKER_IPS -split ',')) {
    $candidato = $valor.Trim()
    if ($candidato -and -not $candidato.Contains('<')) { $ipsConfiguradas += $candidato }
}
if ($env:SPARK_WORKER_IP -and -not $env:SPARK_WORKER_IP.Contains('<')) {
    $ipsConfiguradas = @($env:SPARK_WORKER_IP) + $ipsConfiguradas
}
$ipsConfiguradas = $ipsConfiguradas | Select-Object -Unique

if (-not $IP) {
    $ipsLocales = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -ne '127.0.0.1' }).IPAddress
    $coincidencia = $ipsLocales | Where-Object { $ipsConfiguradas -contains $_ } | Select-Object -First 1
    if ($coincidencia) {
        $IP = $coincidencia
        Write-Host "IP detectada automaticamente: $IP (registrada en .env)" -ForegroundColor Green
    } else {
        $IP = if ($ipsLocales) { ($ipsLocales | Select-Object -First 1) } else { $env:SPARK_WORKER_IP }
        Write-Warning "Esta PC no figura en SPARK_WORKER_IPS (.env). IPs locales: $($ipsLocales -join ', ')"
        Write-Warning "Se usara $IP. Agregue esta IP a SPARK_WORKER_IPS en el .env de la PC 1."
    }
}
$env:SPARK_LOCAL_IP = $IP

$master = if ($env:SPARK_MASTER_URL) { $env:SPARK_MASTER_URL } else { "spark://$($env:SPARK_MASTER_IP):$($env:SPARK_MASTER_PORT)" }

$opciones = @()
if ($env:SPARK_WORKER_CORES)   { $opciones += @('--cores', $env:SPARK_WORKER_CORES) }
if ($env:SPARK_WORKER_MEMORY)  { $opciones += @('--memory', $env:SPARK_WORKER_MEMORY) }

Write-Host "`n=== WORKER ===" -ForegroundColor Cyan
Write-Host "Host    : $IP"
Write-Host "Master  : $master"
Write-Host "Cores   : $($env:SPARK_WORKER_CORES)  Memoria: $($env:SPARK_WORKER_MEMORY)"
Write-Host "UI      : http://$IP`:$($env:SPARK_WORKER_WEBUI_PORT)"
Write-Host "Dejar esta consola abierta.`n"

& $sparkClass org.apache.spark.deploy.worker.Worker `
    --host $IP `
    --webui-port $env:SPARK_WORKER_WEBUI_PORT `
    @opciones `
    $master
