# Cargador comun de variables para todos los scripts PowerShell.
# Se usa con: . (Join-Path $PSScriptRoot 'cargar_env.ps1')

$script:ArchivoEnv = Join-Path $PSScriptRoot '.env'

if (-not (Test-Path $script:ArchivoEnv)) {
    Write-Warning "No se encontro .env en $PSScriptRoot"
    return
}

foreach ($linea in (Get-Content $script:ArchivoEnv -Encoding UTF8)) {
    $texto = $linea.Trim()
    if (-not $texto -or $texto.StartsWith('#')) { continue }
    if ($texto.StartsWith('export ')) { $texto = $texto.Substring(7) }

    $pos = $texto.IndexOf('=')
    if ($pos -lt 1) { continue }

    $clave = $texto.Substring(0, $pos).Trim()
    $valor = $texto.Substring($pos + 1).Trim()

    if ($valor.Length -ge 2 -and $valor[0] -eq $valor[$valor.Length - 1] -and ($valor[0] -eq '"' -or $valor[0] -eq "'")) {
        $valor = $valor.Substring(1, $valor.Length - 2)
    } else {
        $valor = $valor -replace '\s+#.*$', ''
    }

    Set-Item -Path "Env:$clave" -Value $valor
}

Write-Host "[.env] configuracion cargada: $script:ArchivoEnv" -ForegroundColor DarkGray
