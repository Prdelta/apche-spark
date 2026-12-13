# Prepara una PC (Master o Worker): instala PySpark, winutils y copia el proyecto a C:\spark-lab.
# Actualiza las rutas del .env con los valores reales de esta maquina.
# Uso: .\preparar_pc.ps1 -Rol Master      (o -Rol Worker)
param(
    [ValidateSet('Master', 'Worker')][string]$Rol = 'Master',
    [string]$CarpetaDestino = 'C:\spark-lab'
)

$archivoEnv = Join-Path $PSScriptRoot '.env'
if (-not (Test-Path $archivoEnv)) { throw "No se encontro .env en $PSScriptRoot" }

function Set-ValorEnv($clave, $valor) {
    $lineas = Get-Content $archivoEnv -Encoding UTF8
    $encontrada = $false
    for ($i = 0; $i -lt $lineas.Count; $i++) {
        if ($lineas[$i] -match "^\s*$clave=") {
            $lineas[$i] = "$clave=$valor"
            $encontrada = $true
            break
        }
    }
    if (-not $encontrada) { $lineas += "$clave=$valor" }
    Set-Content -Path $archivoEnv -Value $lineas -Encoding UTF8
    Write-Host "  .env -> $clave = $valor" -ForegroundColor DarkGray
}

Write-Host "`n=== PREPARAR PC ($Rol) ===" -ForegroundColor Cyan

# 1) Python
$pythonExe = (Get-Command python -ErrorAction Stop).Source
Write-Host "Python: $pythonExe"

# 2) PySpark
& $pythonExe -c "import pyspark" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Instalando pyspark==4.3.0 ..." -ForegroundColor Yellow
    & $pythonExe -m pip install pyspark==4.3.0
    if ($LASTEXITCODE -ne 0) { throw "No se pudo instalar PySpark" }
}
$pysparkHome = (& $pythonExe -c "import pyspark,os; print(os.path.dirname(pyspark.__file__))").Trim()

# 3) Java
$javaHome = $env:JAVA_HOME
if (-not $javaHome) {
    $javaExe = (Get-Command java -ErrorAction SilentlyContinue).Source
    if ($javaExe) { $javaHome = Split-Path (Split-Path $javaExe -Parent) -Parent }
}
if (-not $javaHome) { Write-Warning "No se encontro JAVA_HOME; completarlo a mano en .env" }

# 4) Winutils
New-Item -ItemType Directory -Force -Path 'C:\hadoop\bin' | Out-Null
if (-not (Test-Path 'C:\hadoop\bin\winutils.exe')) {
    Write-Host "Descargando winutils.exe ..." -ForegroundColor Yellow
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/cdarlint/winutils/master/hadoop-3.3.5/bin/winutils.exe" `
        -OutFile 'C:\hadoop\bin\winutils.exe' -UseBasicParsing
}
Write-Host "winutils.exe: $(Test-Path 'C:\hadoop\bin\winutils.exe')"

# 5) Actualizar .env con rutas reales
Write-Host "Actualizando .env:" -ForegroundColor Cyan
Set-ValorEnv 'SPARK_HOME' $pysparkHome
Set-ValorEnv 'PYSPARK_PYTHON' $pythonExe
if ($javaHome) { Set-ValorEnv 'JAVA_HOME' $javaHome }
Set-ValorEnv 'HADOOP_HOME' 'C:\hadoop'

# 6) Copiar proyecto
New-Item -ItemType Directory -Force -Path $CarpetaDestino | Out-Null
Get-ChildItem -Path $PSScriptRoot -Force | Copy-Item -Destination $CarpetaDestino -Force -Recurse
Write-Host "`nProyecto copiado a: $CarpetaDestino" -ForegroundColor Green

Write-Host "`nSIGUIENTE PASO:" -ForegroundColor Cyan
if ($Rol -eq 'Master') {
    Write-Host "  1) Administrador: .\configurar_firewall.ps1 -Rol Master"
    Write-Host "  2) .\verificar_entorno.ps1"
    Write-Host "  3) .\iniciar_master.ps1"
} else {
    Write-Host "  1) Administrador: .\configurar_firewall.ps1 -Rol Worker"
    Write-Host "  2) .\verificar_entorno.ps1"
    Write-Host "  3) .\iniciar_worker.ps1"
}
Write-Host ""
