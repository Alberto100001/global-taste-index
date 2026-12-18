# Publica el tablero en shinyapps.io.
#
# COMO CORRERLO (Windows bloquea los .ps1 por politica de ejecucion):
#
#   powershell -ExecutionPolicy Bypass -File "E:\Proyectos Claude\06-portafolio\global-taste-index\publicar.ps1"
#
# POR QUE EXISTE ESTE SCRIPT, y no un comando suelto:
#
# El 2026-12-17 se publico con un .rscignore que excluia el .env... y
# rsconnect LO IGNORO. Subieron 24.385 archivos en vez de 29, con el .env
# adentro: las claves de TMDB y de Gemini quedaron en el servidor. No dio
# ningun error. Se descubrio de rebote, porque el toggle "Redactar con IA"
# aparecia en la app publicada y solo se dibuja cuando hay clave.
#
# La leccion: .rscignore no alcanza en esta version (rsconnect-python
# 1.34.1). Lo que SI funciona es -x/--exclude, y se verifico comparando el
# manifiesto: con -x son 50 archivos y sin .env; sin -x son 24.385 con .env.
#
# Los flags viven aca para que no haya que acordarse de ellos. Si se publica
# a mano y se olvida uno, las claves vuelven a viajar sin aviso.
#
# El 2026-12-17, mas tarde, el proyecto gano su propio .venv (antes usaba
# prestado el de cine-ar-insights). Son 480 MB que esta lista tiene que
# excluir: .rscignore ya los nombraba, y .rscignore es justamente lo que no
# funciona. Hay un test que compara esta lista contra las carpetas que
# existen, para que la proxima no dependa de que alguien se acuerde.

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe  = Join-Path $raiz ".venv-deploy\Scripts\rsconnect.exe"

if (-not (Test-Path $exe)) {
    Write-Host "No encuentro rsconnect en $exe" -ForegroundColor Red
    exit 1
}

# Lo que NO viaja. El primero es el que importa.
$fuera = @(
    ".env", ".env.example",      # LAS CLAVES
    "data/raw", "data/snapshots", # 24.324 archivos de cache del ETL
    "data/publicar",              # el zip para Drive: ya esta en el bundle suelto
    "data/remoto",                # lo que la app baja al arrancar: no se sube
    "tests", "docs", ".github",   # no corren en el servidor
    "*.ps1", "*.pyc", "__pycache__", ".pytest_cache", "*.log",
    ".venv", ".venv-deploy",      # 480 MB y 52 MB de entornos locales
    "requirements-dev.txt"        # pytest no corre en el servidor
)
$args = @("deploy", "shiny", $raiz,
          "--name", "albertofrancoprusza",
          "--app-id", "18447765",
          "--entrypoint", "app:app")
foreach ($f in $fuera) { $args += @("-x", $f) }

Write-Host "Publicando. Lo que queda afuera:" -ForegroundColor Cyan
$fuera | ForEach-Object { Write-Host "   $_" -ForegroundColor DarkGray }
Write-Host ""

& $exe @args
exit $LASTEXITCODE
