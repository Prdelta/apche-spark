# Detecta la IP y la subred reales del adaptador con gateway (ideal para hotspot del celular).
# Uso:
#   .\detectar_red.ps1                 -> solo muestra los valores sugeridos
#   .\detectar_red.ps1 -Aplicar -Rol Master   -> escribe la IP local y la subred en .env
#   .\detectar_red.ps1 -Aplicar -Rol Worker   -> ídem para la PC 2
param(
    [switch]$Aplicar,
    [ValidateSet('Master', 'Worker')][string]$Rol = 'Master'
)

function Obtener-RedActiva {
    $configs = Get-CimInstance Win32_NetworkAdapterConfiguration -Filter 'IPEnabled=true' |
        Where-Object { $_.DefaultIPGateway } |
        Sort-Object InterfaceIndex

    if (-not $configs) {
        throw 'No se encontro un adaptador activo con gateway. Conecta ambas PCs al hotspot y reintenta.'
    }

    foreach ($cfg in $configs) {
        $ip = $cfg.IPAddress | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1
        $mascara = $cfg.IPSubnet | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1
        $gateway = $cfg.DefaultIPGateway | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1
        if (-not $ip -or -not $mascara) { continue }

        $ipBytes = [ipaddress]::Parse($ip).GetAddressBytes()
        $maskBytes = [ipaddress]::Parse($mascara).GetAddressBytes()
        $redBytes = for ($i = 0; $i -lt 4; $i++) { $ipBytes[$i] -band $maskBytes[$i] }
        $red = $redBytes -join '.'
        $bits = ($mascara -split '\.' | ForEach-Object { [Convert]::ToString([int]$_, 2).PadLeft(8, '0') }) -join ''
        $prefix = ($bits.ToCharArray() | Where-Object { $_ -eq '1' }).Count

        return [pscustomobject]@{
            Adaptador = $cfg.Description
            IP        = $ip
            Mascara   = $mascara
            Gateway   = $gateway
            Subred    = "$red/$prefix"
        }
    }
    throw 'El adaptador activo no tiene una IP IPv4 valida.'
}

function Set-ValorEnv($clave, $valor) {
    $archivo = Join-Path $PSScriptRoot '.env'
    if (-not (Test-Path $archivo)) { throw "No se encontro $archivo" }
    $lineas = Get-Content $archivo -Encoding UTF8
    $encontrada = $false
    for ($i = 0; $i -lt $lineas.Count; $i++) {
        if ($lineas[$i] -match "^\s*$clave=") {
            $lineas[$i] = "$clave=$valor"
            $encontrada = $true
            break
        }
    }
    if (-not $encontrada) { $lineas += "$clave=$valor" }
    Set-Content -Path $archivo -Value $lineas -Encoding UTF8
    Write-Host "  .env -> $clave = $valor" -ForegroundColor DarkGray
}

$red = Obtener-RedActiva
$prefijoGateway = if ($red.Gateway) { ($red.Gateway -split '\.')[0..2] -join '.' } else { '' }
$esHotspot = $prefijoGateway -in @('192.168.137', '192.168.43', '172.20.10')

Write-Host "`n=== RED DETECTADA ===" -ForegroundColor Cyan
Write-Host "Adaptador : $($red.Adaptador)"
Write-Host "IP local  : $($red.IP)"
Write-Host "Mascara   : $($red.Mascara)"
Write-Host "Gateway   : $($red.Gateway)"
Write-Host "Subred    : $($red.Subred)"
if ($esHotspot) { Write-Host "Parece un hotspot de celular. Verifica que 'Aislar clientes' este DESACTIVADO." -ForegroundColor Yellow }
Write-Host ""

Write-Host "Valores para el .env de la PC 1 (Master):" -ForegroundColor Green
Write-Host "  SPARK_MASTER_IP=$($red.IP)     <- si esta es la PC 1"
Write-Host "  SPARK_WORKER_IP=<IP de la PC 2>"
Write-Host "  FIREWALL_SUBRED=$($red.Subred)"
Write-Host ""
Write-Host "Valores para el .env de la PC 2 (Worker):" -ForegroundColor Green
Write-Host "  SPARK_MASTER_IP=<IP de la PC 1>"
Write-Host "  SPARK_WORKER_IP=$($red.IP)     <- si esta es la PC 2"
Write-Host "  FIREWALL_SUBRED=$($red.Subred)"
Write-Host ""

if ($Aplicar) {
    Write-Host "Aplicando en esta PC (Rol $Rol):" -ForegroundColor Cyan
    Set-ValorEnv 'FIREWALL_SUBRED' $red.Subred
    if ($Rol -eq 'Master') {
        Set-ValorEnv 'SPARK_MASTER_IP' $red.IP
        Write-Host "  Falta completar SPARK_WORKER_IP con la IP de la PC 2." -ForegroundColor Yellow
    } else {
        Set-ValorEnv 'SPARK_WORKER_IP' $red.IP
        Write-Host "  Falta completar SPARK_MASTER_IP con la IP de la PC 1." -ForegroundColor Yellow
    }
    Write-Host "`nDespues, copia el .env actualizado a la otra PC y completa la IP que falta." -ForegroundColor DarkGray
}
Write-Host ""
