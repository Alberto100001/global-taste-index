"""Configuración central: rutas, endpoints y credenciales.

Las credenciales se leen de `.env` (que no se versiona). La app funciona sin
ninguna credencial: TMDB y Gemini son capas opcionales de enriquecimiento. La
espina dorsal — el Top 10 de Netflix — es pública y no pide nada.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
TMDB_CACHE_DIR = RAW_DIR / "tmdb"

for _d in (RAW_DIR, PROCESSED_DIR, TMDB_CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

load_dotenv(APP_DIR / ".env")

TMDB_API_KEY = (os.getenv("TMDB_API_KEY") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.6-flash").strip()
GEMINI_THINKING_LEVEL = (os.getenv("GEMINI_THINKING_LEVEL") or "MEDIUM").strip().upper()
GEMINI_MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS") or 6000)


def tmdb_disponible() -> bool:
    return bool(TMDB_API_KEY)


def ia_disponible() -> bool:
    return bool(GEMINI_API_KEY)


# --- La espina dorsal: Top 10 oficial de Netflix ---------------------------
# Netflix publica estos TSV en Tudum. No es un scrape: es el dato de la empresa,
# abierto. Son tres archivos y entre los tres traen 94 países, 285 semanas de
# historia y las horas vistas a nivel global.
NETFLIX_BASE = "https://www.netflix.com/tudum/top10/data"
NETFLIX_PAISES_TSV = f"{NETFLIX_BASE}/all-weeks-countries.tsv"
NETFLIX_GLOBAL_TSV = f"{NETFLIX_BASE}/all-weeks-global.tsv"
NETFLIX_POPULARES_TSV = f"{NETFLIX_BASE}/most-popular.tsv"

TMDB_BASE_URL = "https://api.themoviedb.org/3"

# --- Archivos derivados ----------------------------------------------------
RANKING_PARQUET = PROCESSED_DIR / "ranking_paises.parquet"
GLOBAL_PARQUET = PROCESSED_DIR / "ranking_global.parquet"
TITULOS_PARQUET = PROCESSED_DIR / "titulos.parquet"
MANIFEST_JSON = PROCESSED_DIR / "manifest.json"

# --- Red --------------------------------------------------------------------
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT") or 60)
HTTP_RETRIES = int(os.getenv("HTTP_RETRIES") or 3)
USER_AGENT = os.getenv("USER_AGENT") or "global-taste-index/1.0 (portafolio)"


def _flag(nombre: str, por_defecto: bool = False) -> bool:
    crudo = os.getenv(nombre)
    if crudo is None:
        return por_defecto
    return crudo.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}


# En shinyapps.io no hay credenciales ni conviene bajar 33 MB al arrancar: el
# bundle viaja con los parquet ya construidos.
#
# **Por defecto apagado, y es a propósito.** El servidor publicado no tiene
# `.env`, así que hereda el default; si el default fuera `True`, el ETL
# quedaría habilitado justo donde no puede correr — sale a Netflix y a TMDB
# por minutos y escribe en un disco que se recicla. Lo peligroso se pide
# explícitamente: el `.env` local lo enciende con GTI_ETL_EN_VIVO=1.
ETL_EN_VIVO = _flag("GTI_ETL_EN_VIVO", por_defecto=False)

# --- El dato publicado aparte ----------------------------------------------
# Actualizar el dato no es un deploy. Un bot corre el ETL los miércoles,
# empaqueta cuatro archivos en un zip y lo publica; la app lo baja al arrancar,
# le pasa seis controles y, si algo falla, sigue con el que viajó en el bundle.
# Todo el detalle: docs/actualizacion-automatica.md
#
# **Tiene que ser un link de descarga directa de un ARCHIVO.** No de una
# carpeta ni de un documento publicado de Google: un documento publicado
# devuelve siempre un .xlsx —texto en celdas— y acá viajan tres parquet y un
# JSON, que en una planilla no entran (la sección 3.1 de esa doc lo mide).
#
# Se deja acá, en el código, y no en `.env`, porque es un link público y
# porque el servidor publicado NO tiene `.env`: si viviera en el `.env`, el
# único lugar donde esto hace falta sería el único donde no estaría.
# Vacío = apagado. Para trabajar en local contra el dato del bundle:
# GTI_DATOS_REMOTOS=0
# El paquete lo publica el bot de GitHub Actions todos los miércoles
# (.github/workflows/actualizar-datos.yml) en un Release de tag fijo `datos`.
# El tag no cambia nunca, así que esta URL tampoco: el bot reemplaza el
# archivo adjunto con `gh release upload --clobber`, que es el equivalente de
# "Gestionar versiones" en Drive. Esta línea no se vuelve a tocar.
REPO_DATOS = "Alberto100001/global-taste-index"
DATOS_URL_POR_DEFECTO = (
    f"https://github.com/{REPO_DATOS}/releases/download/datos/gti-datos.zip"
)

# El archivo de Drive que se usó entre el 2026-12-18 y el bot. Queda acá, sin
# uso, porque sigue siendo el respaldo manual: `actualizar.ps1` arma el mismo
# zip y se puede subir ahí para forzar una actualización desde la PC. Para
# volver a ese camino alcanza con GTI_DATOS_URL en el `.env`.
DATOS_RESPALDO_DRIVE = (
    "https://drive.google.com/uc?export=download&id=1EC7UVAGxyFMLAALCQplfqr2fzwBaJdLr"
)

DATOS_URL = (os.getenv("GTI_DATOS_URL") or DATOS_URL_POR_DEFECTO).strip()
# Segundos para bajar el paquete. Corto a propósito: esto pasa mientras la app
# arranca, y una espera larga se ve igual que una app rota.
DATOS_TIMEOUT = int(os.getenv("GTI_DATOS_TIMEOUT") or 15)
REMOTO_DIR = DATA_DIR / "remoto"

# Encendido cuando hay link, y no al revés. Un interruptor que se puede
# olvidar prendido sin link no hace nada; uno que se puede olvidar apagado con
# link publica un dato viejo sin que nadie se entere.
DATOS_REMOTOS = _flag("GTI_DATOS_REMOTOS", por_defecto=bool(DATOS_URL))

MARCA_AGUA = os.getenv("GTI_MARCA_AGUA") or "Alberto Franco Prusza"

# --- Grupos de países -------------------------------------------------------
# Los 18 de América Latina que publica Netflix. Eran siete elegidos a mano y
# escritos en tres archivos: "LATAM" dejaba afuera a Ecuador, a Bolivia y a
# toda Centroamérica.
LATAM = (
    "Argentina", "Bolivia", "Brazil", "Chile", "Colombia", "Costa Rica",
    "Dominican Republic", "Ecuador", "El Salvador", "Guatemala", "Honduras",
    "Mexico", "Nicaragua", "Panama", "Paraguay", "Peru", "Uruguay", "Venezuela",
)
# La misma región sin Brasil, más España.
HISPANOHABLANTES = tuple(p for p in LATAM if p != "Brazil") + ("Spain",)

# --- Umbrales de las señales ------------------------------------------------
# Ninguno es un número de industria inventado: o sale del propio dato, o es una
# convención declarada en la portada del tablero.

# Un título que estuvo en el Top 10 de al menos esta proporción de los países
# con datos esa semana se considera "global".
SENAL_ALCANCE_GLOBAL = float(os.getenv("GTI_ALCANCE_GLOBAL") or 0.50)
# Por debajo de esta proporción, el título es "local": casi nadie más lo vio.
SENAL_ALCANCE_LOCAL = float(os.getenv("GTI_ALCANCE_LOCAL") or 0.05)
# Semanas mínimas con datos para que un país entre en los rankings comparativos.
SENAL_MIN_SEMANAS_PAIS = int(os.getenv("GTI_MIN_SEMANAS_PAIS") or 12)
# Un título con esta cantidad de semanas acumuladas en el Top 10 es un "ancla".
SENAL_SEMANAS_ANCLA = int(os.getenv("GTI_SEMANAS_ANCLA") or 8)
# Un título "ancla" tiene que haber durado Y viajado. Sin el piso de países, el
# resumen levantaba como titular un título que aguantó 51 semanas en el Top 10
# de UN solo país: una rareza local contada como fenómeno global. Diez países es
# aproximadamente el 10% de los 94 que publica Netflix.
SENAL_PAISES_ANCLA = int(os.getenv("GTI_PAISES_ANCLA") or 10)
# Cobertura mínima del cruce con TMDB para que las lecturas por género se
# muestren sin advertencia.
SENAL_COBERTURA_MINIMA = float(os.getenv("GTI_COBERTURA_MINIMA") or 60.0)
# Días sin que Netflix publique una semana nueva antes de avisar que la fuente
# se atrasó. Publica los martes, así que 10 días ya es anomalía.
SENAL_FUENTE_VIEJA_DIAS = int(os.getenv("GTI_FUENTE_VIEJA_DIAS") or 10)

# Pisos de la métrica de afinidad (round 4). Sin piso, un título con dos
# apariciones en un solo país da un múltiplo enorme y vacío; con estos, ningún
# mercado de los 93 baja de 32 títulos, así que el gráfico nunca sale vacío.
AFINIDAD_PISO_GLOBAL = int(os.getenv("GTI_AFINIDAD_PISO_GLOBAL") or 20)
AFINIDAD_PISO_LOCAL = int(os.getenv("GTI_AFINIDAD_PISO_LOCAL") or 4)

# El sitio del que este tablero es una sección. La página de inicio la sirve
# esta misma app: `publicar.ps1` copia acá la carpeta `web` del proyecto
# `inicio`, que es donde se edita. Sin esa copia (el repositorio público no la
# trae) la app abre el tablero directo y el enlace va a la versión de GitHub.
CARPETA_INICIO = APP_DIR / "inicio"
HAY_INICIO = (CARPETA_INICIO / "index.html").exists()
# Lo mismo con el otro proyecto, que se edita en `que-cocino`.
CARPETA_COCINA = APP_DIR / "cocina"
HAY_COCINA = HAY_INICIO and (CARPETA_COCINA / "index.html").exists()
SITIO_INICIO_GITHUB = "https://alberto100001.github.io/"
SITIO_COCINA = "https://alberto100001.github.io/que-cocino/"
CARPETA_ESCUELAS = APP_DIR / "escuelas"
HAY_ESCUELAS = HAY_INICIO and (CARPETA_ESCUELAS / "index.html").exists()
SITIO_ESCUELAS = "https://alberto100001.github.io/escuelas/"
