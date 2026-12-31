# Actualiza el dato del tablero y deja el paquete listo para subir a Drive.
#
# COMO CORRERLO (Windows bloquea los .ps1 por politica de ejecucion):
#
#   powershell -ExecutionPolicy Bypass -File "E:\Proyectos Claude\06-portafolio\global-taste-index\actualizar.ps1"
#
# QUE HACE
#   1. Corre el ETL (Netflix Tudum + TMDB)        ~47 s con la cache caliente
#   2. Verifica el resultado contra el anterior   el historico solo crece
#   3. Arma data\publicar\gti-datos.zip           cuatro archivos y el modelo, por nombre
#
# QUE NO HACE
#   No publica en shinyapps.io. Con la arquitectura de Drive
#   (docs\actualizacion-automatica.md) actualizar el dato ya no es un deploy.
#
# POR QUE LA LISTA DE ARCHIVOS ES EXPLICITA
#   El 2026-12-17 un barrido de carpeta mando el .env al servidor: 24.385
#   archivos en vez de 29, con las claves de TMDB y Gemini adentro, y sin un
#   solo error. Aca se nombran los archivos que viajan. Lo que no
#   esta en la lista no se sube, aunque este en la carpeta.

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
$py   = Join-Path $raiz ".venv\Scripts\python.exe"
$proc = Join-Path $raiz "data\processed"
$dest = Join-Path $raiz "data\publicar"

if (-not (Test-Path $py)) { Write-Host "No encuentro el interprete en $py" -ForegroundColor Red; exit 1 }

# --- 0. Como estabamos antes, para poder comparar despues ------------------
$antes = 0
$manifestViejo = Join-Path $proc "manifest.json"
if (Test-Path $manifestViejo) {
    $m = Get-Content $manifestViejo -Raw | ConvertFrom-Json
    $antes = [int]$m.pasos.ranking_paises.filas
    Write-Host "Dato actual: $antes filas, generado $($m.generado_en)" -ForegroundColor DarkGray
}

# --- 1. El ETL -------------------------------------------------------------
Write-Host "`nCorriendo el ETL..." -ForegroundColor Cyan
$env:PYTHONPATH = $raiz
& $py -m src.etl.pipeline --force
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nEl ETL fallo. No se arma ningun paquete." -ForegroundColor Red
    Write-Host "La ultima version buena sigue en Drive y la app sigue andando." -ForegroundColor DarkGray
    exit 1
}

# --- 2. Verificar ----------------------------------------------------------
# La verificacion y el zip los hace src/etl/empaquetar.py, no este script.
# Lo mismo corre el bot de GitHub Actions en Linux: si la regla viviera en los
# dos lados, el dia que se separen va a ser el dia que una de las dos publique
# dato roto. Compara contra el paquete QUE ESTA PUBLICADO, no contra el de
# disco, que es lo unico que significa algo.
& $py -m src.etl.empaquetar
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nNo se empaqueto. El dato publicado se queda como esta." -ForegroundColor Red
    exit 1
}

$zip = Join-Path $dest "gti-datos.zip"
$mb = [math]::Round((Get-Item $zip).Length / 1MB, 2)
Write-Host "`nListo: $zip ($mb MB)" -ForegroundColor Green
Write-Host "`nAhora en Drive: boton derecho sobre el archivo -> Gestionar versiones" -ForegroundColor Cyan
Write-Host "-> Subir nueva version. Asi el id no cambia y el link sigue sirviendo." -ForegroundColor Cyan
Write-Host "`n(Con el bot de GitHub Actions andando, esto no hace falta: el bot" -ForegroundColor DarkGray
Write-Host " corre solo los miercoles. Este script queda para forzar una" -ForegroundColor DarkGray
Write-Host " actualizacion desde la PC.)" -ForegroundColor DarkGray

# --- Para programarlo los martes a las 21:00 -------------------------------
# Netflix publica los martes ~20:00 GMT (17:00 en Argentina). A las 21:00
# local ya esta arriba con margen de sobra. El comando, una sola vez:
#
#   schtasks /create /tn "GTI - actualizar dato" /sc weekly /d TUE /st 21:00 `
#     /tr "powershell -ExecutionPolicy Bypass -File \"$raiz\actualizar.ps1\""
#
# Ojo: la tarea corre el ETL y arma el zip, pero NO lo sube. Subirlo
# automaticamente pide credenciales de Drive; ver docs\actualizacion-automatica.md.
