# Chequeo de entorno. Lee toda la configuracion desde .env.
# Uso:  .\verificar_entorno.ps1
#       .\verificar_entorno.ps1 -OtroIP 192.168.1.10
param([string]$OtroIP = "")

. (Join-Path $PSScriptRoot 'cargar_env.ps1')
if (-not $OtroIP) { $OtroIP = $env:SPARK_MASTER_IP }

Write-Host "`n========== JAVA ==========" -ForegroundColor Cyan
& java -version 2>&1 | ForEach-Object { Write-Host $_ }
Write-Host "JAVA_HOME = $env:JAVA_HOME"

Write-Host "`n========== PYTHON ==========" -ForegroundColor Cyan
python --version
Write-Host "python.exe = $((Get-Command python -ErrorAction SilentlyContinue).Source)"
python -c "import sys; print('Python:', sys.version.split()[0])"
python -c "import pyspark; print('PySpark:', pyspark.__version__)" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Warning "PySpark no importa. Instalar: pip install pyspark==4.3.0" }

Write-Host "`n========== HADOOP_HOME / WINUTILS ==========" -ForegroundColor Cyan
if ($env:HADOOP_HOME) {
    $winutils = Join-Path $env:HADOOP_HOME 'bin\winutils.exe'
    Write-Host "HADOOP_HOME = $env:HADOOP_HOME"
    Write-Host "winutils.exe : $(Test-Path $winutils)"
    if (-not (Test-Path $winutils)) { Write-Warning "Falta winutils.exe (ver GUIA_2_PC_WINDOWS.md, seccion 1)" }
} else {
    Write-Warning "HADOOP_HOME no configurado. Spark en Windows fallara sin winutils.exe."
}

Write-Host "`n========== SPARK_HOME ==========" -ForegroundColor Cyan
if ($env:SPARK_HOME) {
    Write-Host "SPARK_HOME = $env:SPARK_HOME"
    $sparkClass = Join-Path $env:SPARK_HOME 'bin\spark-class.cmd'
    $sparkSubmit = Join-Path $env:SPARK_HOME 'bin\spark-submit.cmd'
    Write-Host "spark-class.cmd  : $(Test-Path $sparkClass)"
    Write-Host "spark-submit.cmd : $(Test-Path $sparkSubmit)"
    if (Test-Path $sparkSubmit) { & $sparkSubmit --version 2>&1 | Select-String "version" }
} else {
    Write-Warning "SPARK_HOME no configurado en .env"
}

Write-Host "`n========== CONFIG .env ==========" -ForegroundColor Cyan
Write-Host "Master IP / puerto : $($env:SPARK_MASTER_IP):$($env:SPARK_MASTER_PORT)"
$ipsWorkers = @()
foreach ($valor in (($env:SPARK_WORKER_IPS, $env:SPARK_WORKER_IP) -join ',' -split ',')) {
    $candidato = $valor.Trim()
    if ($candidato -and -not $candidato.Contains('<')) { $ipsWorkers += $candidato }
}
$ipsWorkers = $ipsWorkers | Select-Object -Unique
Write-Host "Workers configurados ($($ipsWorkers.Count)) : $($ipsWorkers -join ', ')"
Write-Host "Cores max / particiones : $($env:SPARK_CORES_MAX) / $($env:PARTICIONES)"
Write-Host "Driver / BlockPort : $($env:SPARK_DRIVER_PORT) / $($env:SPARK_BLOCKMANAGER_PORT)"
$csv = $env:CSV_PATH
if (-not [System.IO.Path]::IsPathRooted($csv)) { $csv = Join-Path $PSScriptRoot $csv }
Write-Host "CSV  : $csv -> $(Test-Path $csv)"
$script = $env:SCRIPT_PATH
if (-not [System.IO.Path]::IsPathRooted($script)) { $script = Join-Path $PSScriptRoot $script }
Write-Host "Script : $script -> $(Test-Path $script)"

Write-Host "`n========== IPs LOCALES ==========" -ForegroundColor Cyan
Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -ne '127.0.0.1' } |
    Select-Object IPAddress, InterfaceAlias | Format-Table -AutoSize

Write-Host "`n========== CONECTIVIDAD ==========" -ForegroundColor Cyan
foreach ($ipRemota in $ipsWorkers) {
    if ($ipRemota -eq $env:SPARK_MASTER_IP) { Write-Host "($ipRemota es esta PC Master; se omite)" -ForegroundColor DarkGray; continue }
    foreach ($p in @($env:SPARK_MASTER_PORT, $env:SPARK_MASTER_WEBUI_PORT, $env:SPARK_DRIVER_PORT, $env:SPARK_BLOCKMANAGER_PORT)) {
        $r = Test-NetConnection -ComputerName $ipRemota -Port $p -WarningAction SilentlyContinue -InformationLevel Quiet
        Write-Host ("{0}:{1} -> {2}" -f $ipRemota, $p, $(if ($r) { "ABIERTO" } else { "CERRADO" }))
    }
    $uiWorker = Test-NetConnection -ComputerName $ipRemota -Port $env:SPARK_WORKER_WEBUI_PORT -WarningAction SilentlyContinue -InformationLevel Quiet
    Write-Host ("{0}:{1} (Worker UI) -> {2}" -f $ipRemota, $env:SPARK_WORKER_WEBUI_PORT, $(if ($uiWorker) { "ABIERTO" } else { "CERRADO" }))
}
Write-Host "`nFin del chequeo.`n"
