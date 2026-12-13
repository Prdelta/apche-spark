# Abre los puertos del .env solo para la subred de laboratorio.
# Ejecutar como Administrador en cada PC:
#   PC 1 (Master + Driver):  .\configurar_firewall.ps1 -Rol Master
#   PCs 2-4 (Workers):       .\configurar_firewall.ps1 -Rol Worker
param([ValidateSet('Master', 'Worker', 'Ambos')][string]$Rol = 'Master')

. (Join-Path $PSScriptRoot 'cargar_env.ps1')

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Ejecutar PowerShell como Administrador para crear reglas de firewall."
}

$subred = $env:FIREWALL_SUBRED
$reglas = @()
if ($Rol -in @('Master', 'Ambos')) {
    $reglas += @(
        @{ Nombre = "Spark Master $($env:SPARK_MASTER_PORT)"; Puerto = $env:SPARK_MASTER_PORT },
        @{ Nombre = "Spark Master UI $($env:SPARK_MASTER_WEBUI_PORT)"; Puerto = $env:SPARK_MASTER_WEBUI_PORT },
        @{ Nombre = "Spark Driver $($env:SPARK_DRIVER_PORT)"; Puerto = $env:SPARK_DRIVER_PORT },
        @{ Nombre = "Spark BlockManager $($env:SPARK_BLOCKMANAGER_PORT)"; Puerto = $env:SPARK_BLOCKMANAGER_PORT },
        @{ Nombre = "Spark Driver UI $($env:SPARK_DRIVER_UI_PORT)"; Puerto = $env:SPARK_DRIVER_UI_PORT },
        @{ Nombre = "Dashboard en vivo $($env:DASHBOARD_PORT)"; Puerto = $env:DASHBOARD_PORT }
    )
}
if ($Rol -in @('Worker', 'Ambos')) {
    # En una PC worker escuchan: la UI del Worker y el BlockManager de sus
    # executors (las tareas devuelven datos por ese puerto). Ambos deben
    # estar abiertos para la subred del laboratorio.
    $reglas += @(
        @{ Nombre = "Spark Worker UI $($env:SPARK_WORKER_WEBUI_PORT)"; Puerto = $env:SPARK_WORKER_WEBUI_PORT },
        @{ Nombre = "Spark BlockManager Worker $($env:SPARK_BLOCKMANAGER_PORT)"; Puerto = $env:SPARK_BLOCKMANAGER_PORT }
    )
}

foreach ($regla in $reglas) {
    if (Get-NetFirewallRule -DisplayName $regla.Nombre -ErrorAction SilentlyContinue) {
        Write-Host "Ya existe: $($regla.Nombre)" -ForegroundColor DarkGray
    } else {
        New-NetFirewallRule -DisplayName $regla.Nombre -Direction Inbound -Protocol TCP `
            -LocalPort $regla.Puerto -RemoteAddress $subred -Action Allow | Out-Null
        Write-Host "Creada: $($regla.Nombre) -> $subred" -ForegroundColor Green
    }
}
