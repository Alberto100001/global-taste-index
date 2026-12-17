# Registra la credencial de shinyapps.io en rsconnect.
#
# Por que existe este script: el comando que da shinyapps.io viene con "\"
# al final de cada linea (continuacion de linea de Unix). PowerShell no la
# entiende, parte el comando en pedazos y ademas expande el "\" suelto como
# si fuera una ruta. Pegarlo a mano falla siempre.
#
# Aca los valores entran por Read-Host: no pasan por el parser del shell, no
# quedan en el historial de la terminal y no se escriben en ningun archivo.
#
# Se corre UNA sola vez; despues la credencial queda guardada en tu perfil.
#
# COMO CORRERLO. Windows bloquea los .ps1 por politica de ejecucion, asi que
# ".\registrar-credencial.ps1" devuelve "la ejecucion de scripts esta
# deshabilitada en este sistema". Se saltea SOLO para esta corrida con:
#
#   powershell -ExecutionPolicy Bypass -File "E:\Proyectos Claude\06-portafolio\global-taste-index\registrar-credencial.ps1"
#
# No cambia la politica del sistema: vale para ese proceso y nada mas. No
# hace falta Set-ExecutionPolicy, que si la cambiaria de forma permanente.

$ErrorActionPreference = "Stop"
$raiz    = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe     = Join-Path $raiz ".venv-deploy\Scripts\rsconnect.exe"
$cuenta  = "albertofrancoprusza"

if (-not (Test-Path $exe)) {
    Write-Host "No encuentro rsconnect en $exe" -ForegroundColor Red
    Write-Host "Falta crear el venv de deploy." -ForegroundColor Red
    exit 1
}

function Read-Secreto {
    param([string]$Etiqueta)
    $seguro = Read-Host "Pega el $Etiqueta y dale Enter" -AsSecureString
    $bstr   = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro)
    try   { return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

Write-Host ""
Write-Host "Los dos valores estan en shinyapps.io -> Account -> Tokens -> Show." -ForegroundColor Cyan
Write-Host "No se van a ver mientras los pegas. Es a proposito." -ForegroundColor DarkGray
Write-Host ""

$token  = (Read-Secreto "TOKEN").Trim()
$secret = (Read-Secreto "SECRET").Trim()

if (-not $token -or -not $secret) {
    Write-Host "Falto alguno de los dos. No se registro nada." -ForegroundColor Red
    exit 1
}

# Si lo que pego trae el comando entero en vez del valor, avisar en vez de
# mandarselo a rsconnect y recibir un error incomprensible.
foreach ($par in @(@("TOKEN", $token), @("SECRET", $secret))) {
    if ($par[1] -match '\s|--|\\') {
        Write-Host ""
        Write-Host "El $($par[0]) tiene espacios, '--' o '\': parece el comando entero," -ForegroundColor Red
        Write-Host "no el valor. Copia solo el valor y volve a correr esto." -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "TOKEN  recibido: $($token.Length) caracteres"
Write-Host "SECRET recibido: $($secret.Length) caracteres"
Write-Host ""

& $exe add --account $cuenta --name $cuenta --token $token --secret $secret
if ($LASTEXITCODE -ne 0) {
    Write-Host "rsconnect add fallo (codigo $LASTEXITCODE)." -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Quedo registrado. Esto es lo que tiene guardado ahora:" -ForegroundColor Green
& $exe list
