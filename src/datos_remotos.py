"""Trae el dato desde un archivo publicado; si no puede, usa el del bundle.

POR QUÉ EXISTE
    Hasta acá, actualizar el dato era un deploy: correr el ETL, armar el
    bundle, subir 29 archivos a shinyapps.io y esperar tres minutos. Esto lo
    corta en dos: el ETL sigue corriendo en la PC (es donde están la caché de
    TMDB y la clave), empaqueta con `actualizar.ps1`, y el paquete vive en un
    solo archivo público. La app lo baja al arrancar. Publicar una semana
    nueva pasa a ser reemplazar el contenido de ese archivo.

LA REGLA DE ORO
    **Un dato remoto que no se puede verificar no se usa.** La app arranca con
    los parquet del bundle, que son buenos aunque sean viejos. El remoto sólo
    los reemplaza si pasa todos los controles. Cualquier falla —la red, el
    formato, el contenido— deja el bundle en pie y queda dicho en pantalla.
    Nunca se sirve un dato a medio bajar ni medio validado.

QUÉ SE VERIFICA, Y POR QUÉ CADA COSA
    1. Que sea un zip                 un HTML de error también devuelve 200
    2. Que traiga esos cuatro nombres, a lo sumo el modelo, y ninguno más,
       ni rutas  (zip-slip)
    3. Que descomprimido no reviente  (zip bomb: 128 MB de techo)
    4. Que el manifest se entienda    sin él no hay con qué comparar
    5. Que no tenga MENOS filas       el histórico de Netflix sólo crece;
                                      menos filas es una corrida rota, no una
                                      semana floja
    6. Que cada parquet tenga sus columnas  una columna que cambió de nombre
                                      rompe la app a mitad de un gráfico, no
                                      al arrancar, que es mucho peor

    Los controles 5 y 6 se hacen leyendo sólo el pie del parquet (pyarrow lee
    el footer: cantidad de filas y esquema), así que verificar no cuesta
    cargar 530.800 filas dos veces.

LO QUE NO RESUELVE
    La narrativa con IA sigue muerta en producción: shinyapps.io gratuito no
    tiene variables de entorno, así que no hay dónde poner la clave de Gemini.
    Eso no es un problema de dato.
"""
from __future__ import annotations

import io
import json
import logging
import shutil
import zipfile
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from . import config

log = logging.getLogger(__name__)

# Los cuatro archivos que arma `actualizar.ps1`, por nombre. La lista es
# explícita a propósito: el 2026-12-17 un barrido de carpeta mandó el .env al
# servidor. Lo que no está acá no entra, aunque venga en el zip.
ESPERADOS = (
    "ranking_paises.parquet",
    "ranking_global.parquet",
    "titulos.parquet",
    "manifest.json",
)

# Los que pueden venir y no son motivo de rechazo si faltan. El modelo es
# degradable en el ETL —si el ajuste falla, el dato se publica igual—, así que
# acá también: sin él se usa el del bundle.
OPCIONALES = ("modelo.json",)

# Lo que la vista del modelo lee sin preguntar. Un modelo sin esto la rompe.
CLAVES_MODELO = ("variables", "medias", "desvios", "beta", "coeficientes",
                 "entrenamiento", "prueba")

# Columnas que la app usa de cada tabla. No es el esquema completo: es el
# mínimo sin el cual algún gráfico se cae.
COLUMNAS_MINIMAS = {
    "ranking_paises.parquet": ("semana", "pais", "categoria", "puesto", "titulo"),
    "ranking_global.parquet": ("semana", "categoria", "puesto", "titulo", "horas_vistas"),
    "titulos.parquet": ("titulo", "categoria", "apariciones", "paises", "tmdb_id"),
}

TECHO_DESCARGA = 64 * 1024 * 1024       # lo que se acepta bajar
TECHO_DESCOMPRIMIDO = 128 * 1024 * 1024  # lo que se acepta descomprimir


class DatoInvalido(Exception):
    """El paquete llegó, pero no es el que la app puede usar."""


@dataclass(frozen=True)
class Origen:
    """De dónde salió el dato que está en pantalla, y por qué."""

    fuente: str = "bundle"      # "remoto" | "bundle"
    motivo: str = "no configurado"
    generado_en: str = ""       # el `generado_en` del manifest que se usó
    bytes: int = 0
    revisado_en: str = ""

    @property
    def es_remoto(self) -> bool:
        return self.fuente == "remoto"


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# Descarga
# --------------------------------------------------------------------------- #
def _descargar(url: str) -> bytes:
    """Baja la URL con techo de tamaño. Devuelve los bytes o levanta."""
    import requests

    with requests.get(
        url,
        timeout=config.DATOS_TIMEOUT,
        stream=True,
        headers={"User-Agent": config.USER_AGENT},
        allow_redirects=True,
    ) as r:
        r.raise_for_status()
        largo = r.headers.get("Content-Length")
        if largo and int(largo) > TECHO_DESCARGA:
            raise DatoInvalido(f"el archivo pesa {int(largo)} bytes, más del techo")
        buf = bytearray()
        for trozo in r.iter_content(chunk_size=256 * 1024):
            buf += trozo
            if len(buf) > TECHO_DESCARGA:
                raise DatoInvalido("la descarga pasó el techo de tamaño")
    return bytes(buf)


# --------------------------------------------------------------------------- #
# Verificación
# --------------------------------------------------------------------------- #
def _filas_del_bundle() -> int:
    """Cuántas filas tiene el dato que ya viaja en el bundle. 0 si no hay."""
    try:
        man = json.loads(config.MANIFEST_JSON.read_text(encoding="utf-8"))
        return int(man["pasos"]["ranking_paises"]["filas"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def verificar(crudo: bytes) -> dict:
    """Controla el paquete entero. Devuelve su manifest; o levanta DatoInvalido."""
    if crudo[:1] == b"<":
        raise DatoInvalido(
            "el servidor devolvió HTML, no un archivo: revisá que el link sea "
            "de descarga directa y que el archivo sea público"
        )
    if not zipfile.is_zipfile(io.BytesIO(crudo)):
        raise DatoInvalido("lo que llegó no es un zip")

    with zipfile.ZipFile(io.BytesIO(crudo)) as z:
        # La lista de nombres es blanca, no negra: tiene que estar exactamente
        # esto y nada más. Es lo que hace imposible el zip-slip sin un control
        # aparte — un `../../app.py` no está en ESPERADOS, así que ni se mira,
        # y `_guardar` escribe sólo con esos nombres literales.
        nombres = z.namelist()
        faltan = [n for n in ESPERADOS if n not in nombres]
        if faltan:
            raise DatoInvalido("faltan en el zip: " + ", ".join(faltan))
        sobran = [n for n in nombres if n not in ESPERADOS + OPCIONALES]
        if sobran:
            raise DatoInvalido("el zip trae de más: " + ", ".join(sobran))
        if sum(i.file_size for i in z.infolist()) > TECHO_DESCOMPRIMIDO:
            raise DatoInvalido("descomprimido pasa el techo de tamaño")

        try:
            man = json.loads(z.read("manifest.json").decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DatoInvalido(f"el manifest no se entiende: {exc}") from exc
        try:
            filas = int(man["pasos"]["ranking_paises"]["filas"])
        except (KeyError, TypeError, ValueError) as exc:
            raise DatoInvalido("el manifest no dice cuántas filas trae") from exc

        piso = _filas_del_bundle()
        if piso and filas < piso:
            raise DatoInvalido(
                f"trae {filas} filas y el bundle tiene {piso}: el histórico de "
                "Netflix sólo crece, así que esto es una corrida rota"
            )

        if "modelo.json" in nombres:
            try:
                mod = json.loads(z.read("modelo.json").decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise DatoInvalido(f"el modelo no se entiende: {exc}") from exc
            if not isinstance(mod, dict) or any(c not in mod for c in CLAVES_MODELO):
                raise DatoInvalido("el modelo vino incompleto")

        import pyarrow.parquet as pq

        for nombre, minimas in COLUMNAS_MINIMAS.items():
            try:
                pie = pq.ParquetFile(io.BytesIO(z.read(nombre)))
                columnas = set(pie.schema_arrow.names)
                n_filas = pie.metadata.num_rows
            except Exception as exc:  # pyarrow levanta de todo
                raise DatoInvalido(f"{nombre} no se puede leer: {exc}") from exc
            ausentes = [c for c in minimas if c not in columnas]
            if ausentes:
                raise DatoInvalido(f"{nombre} no trae {', '.join(ausentes)}")
            if n_filas <= 0:
                raise DatoInvalido(f"{nombre} vino vacío")
            if nombre == "ranking_paises.parquet" and n_filas != filas:
                raise DatoInvalido(
                    f"el manifest dice {filas} filas y el parquet trae {n_filas}"
                )
    return man


# --------------------------------------------------------------------------- #
# Sincronización
# --------------------------------------------------------------------------- #
def _guardar(crudo: bytes, destino: Path) -> None:
    """Escribe los archivos del paquete. Primero al costado, después de una."""
    taller = destino.parent / (destino.name + ".parcial")
    if taller.exists():
        shutil.rmtree(taller, ignore_errors=True)
    taller.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(crudo)) as z:
        presentes = set(z.namelist())
        for nombre in ESPERADOS + tuple(n for n in OPCIONALES if n in presentes):
            (taller / nombre).write_bytes(z.read(nombre))
    # Recién acá, con todos ya escritos, se reemplaza la carpeta buena.
    # Si el proceso se muere a mitad de la escritura, lo que queda a medias es
    # `.parcial`, que nadie lee.
    if destino.exists():
        shutil.rmtree(destino, ignore_errors=True)
    taller.rename(destino)


def sincronizar() -> Origen:
    """Intenta traer el dato remoto. Devuelve de dónde quedó leyendo la app.

    No levanta nunca: una falla acá no puede ser una app que no arranca.
    """
    revisado = _ahora()
    if not config.DATOS_REMOTOS:
        return Origen(motivo="apagado por configuración", revisado_en=revisado)
    if not config.DATOS_URL:
        return Origen(motivo="falta el link del archivo", revisado_en=revisado)

    try:
        crudo = _descargar(config.DATOS_URL)
        man = verificar(crudo)
        _guardar(crudo, config.REMOTO_DIR)
    except DatoInvalido as exc:
        log.warning("Dato remoto rechazado (%s). Se usa el del bundle.", exc)
        return Origen(motivo=str(exc), revisado_en=revisado)
    except Exception as exc:  # red, DNS, timeout, disco
        log.warning("No se pudo traer el dato remoto (%s). Se usa el del bundle.",
                    exc)
        return Origen(motivo=f"no se pudo bajar: {exc}", revisado_en=revisado)

    log.info("Dato remoto en uso: %s, %d bytes", man.get("generado_en", "?"),
             len(crudo))
    return Origen(
        fuente="remoto",
        motivo="verificado",
        generado_en=str(man.get("generado_en") or ""),
        bytes=len(crudo),
        revisado_en=revisado,
    )


def rutas(origen: Origen) -> dict[str, Path]:
    """Los archivos que la app tiene que leer, según el origen."""
    base = config.REMOTO_DIR if origen.es_remoto else config.PROCESSED_DIR
    salida = {n: base / n for n in ESPERADOS}
    for n in OPCIONALES:
        # Un paquete anterior a que el modelo viajara no lo trae.
        salida[n] = base / n if (base / n).exists() else config.PROCESSED_DIR / n
    return salida


def preparar() -> tuple[dict[str, Path], Origen]:
    """Sincroniza y devuelve de dónde leer. Un solo llamado por proceso.

    Si el remoto se verificó pero después los archivos no están donde deberían
    —un disco que se recicló entre la escritura y la lectura—, cae al bundle
    en vez de arrancar sin dato.
    """
    origen = sincronizar()
    if origen.es_remoto:
        destino = rutas(origen)
        if not all(destino[n].exists() for n in ESPERADOS):
            log.warning("El dato remoto se verificó pero no está en disco.")
            origen = replace(origen, fuente="bundle",
                             motivo="se verificó pero no quedó en disco")
    return rutas(origen), origen
