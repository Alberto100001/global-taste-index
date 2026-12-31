"""Arma el paquete de datos y se niega si el dato nuevo es peor que el publicado.

POR QUÉ ES UN MÓDULO Y NO UN PEDAZO DE SCRIPT
    Esto lo corren dos lugares: `actualizar.ps1` en la PC de Alberto y el bot
    de GitHub Actions en un runner Linux. Si la verificación viviera en los
    dos, se irían separando, y el día que se separen va a ser el día que una
    de las dos publique dato roto. Vive acá, una sola vez, y los dos la
    llaman.

LA VERIFICACIÓN
    El histórico del Top 10 de Netflix **sólo crece**: cada martes se suma una
    semana y no se borra ninguna. Medido sobre la serie entera: 285 semanas,
    284 intervalos, todos de exactamente 7 días, cero excepciones. Así que una
    corrida que devuelve MENOS filas que lo que ya está publicado no es una
    semana floja: es un ETL que se cortó a la mitad, o una fuente que cambió
    de forma. Se niega a empaquetar y el dato publicado se queda como está.

    El piso sale del paquete que está publicado ahora mismo, no de un archivo
    local. En un runner limpio no hay "lo anterior" en disco, y comparar
    contra nada es no comparar.

    Que la cantidad de filas no cambie **no** es motivo para no publicar: el
    cruce con TMDB sí se mueve entre semanas (tapas que aparecen después del
    estreno, puntajes que cambian), y esa es justamente la parte que alimenta
    las imágenes del landing.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import sys
import zipfile
from pathlib import Path

from src import config, datos_remotos

log = logging.getLogger(__name__)

DESTINO_POR_DEFECTO = config.DATA_DIR / "publicar" / "gti-datos.zip"


def _filas_de_manifest(man: dict) -> int:
    try:
        return int(man["pasos"]["ranking_paises"]["filas"])
    except (KeyError, TypeError, ValueError):
        return 0


def _descargar_publicado(url: str) -> bytes:
    """Un punto solo por donde sale a la red, para poder probar el resto."""
    return datos_remotos._descargar(url)


def filas_publicadas(url: str) -> int:
    """Filas del paquete que está publicado ahora. 0 si no hay o no se entiende.

    No levanta: que el paquete anterior no se pueda leer no puede impedir
    publicar el nuevo. Lo que hace es quedarse sin piso, y lo dice.
    """
    if not url:
        return 0
    try:
        crudo = _descargar_publicado(url)
        with zipfile.ZipFile(io.BytesIO(crudo)) as z:
            man = json.loads(z.read("manifest.json").decode("utf-8"))
        return _filas_de_manifest(man)
    except Exception as exc:  # red, 404, zip ilegible
        log.warning("No se pudo leer el paquete publicado (%s). Se empaqueta "
                    "sin piso de comparación.", exc)
        return 0


def filas_locales() -> int:
    """Filas del dato que el ETL acaba de dejar en data/processed."""
    try:
        return _filas_de_manifest(
            json.loads(config.MANIFEST_JSON.read_text(encoding="utf-8"))
        )
    except (OSError, ValueError):
        return 0


def empaquetar(destino: Path = DESTINO_POR_DEFECTO) -> Path:
    """Escribe el zip con los cuatro archivos y el modelo, por nombre.

    El modelo viaja con el dato con el que se entrenó. Hasta el 2026-12-30 no
    viajaba: el bot lo reentrenaba cada semana y la app seguía mostrando el
    del último deploy. Es opcional porque su ajuste es degradable en el ETL.

    La lista es explícita y no un barrido de carpeta. El 2026-12-17 un barrido
    mandó el `.env` al servidor: 24.385 archivos en vez de 29, con las claves
    adentro, y sin un solo error. Lo que no está en la lista no viaja, aunque
    esté en la carpeta.
    """
    faltan = [n for n in datos_remotos.ESPERADOS
              if not (config.PROCESSED_DIR / n).exists()]
    if faltan:
        raise FileNotFoundError(
            "el ETL no dejó estos archivos: " + ", ".join(faltan))

    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre in datos_remotos.ESPERADOS:
            z.write(config.PROCESSED_DIR / nombre, nombre)
        for nombre in datos_remotos.OPCIONALES:
            if (config.PROCESSED_DIR / nombre).exists():
                z.write(config.PROCESSED_DIR / nombre, nombre)
            else:
                log.warning("El paquete va sin %s: la app usa el del bundle.", nombre)
    return destino


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--comparar-con", default=config.DATOS_URL,
                    help="URL del paquete publicado, de donde sale el piso de "
                         "filas. Por defecto, el que usa la app.")
    ap.add_argument("--destino", type=Path, default=DESTINO_POR_DEFECTO)
    ap.add_argument("--sin-piso", action="store_true",
                    help="No compara contra lo publicado. Sólo para la "
                         "primera vez, cuando todavía no hay nada publicado.")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    ahora = filas_locales()
    if ahora <= 0:
        log.error("No hay dato local para empaquetar. ¿Corrió el ETL?")
        return 1

    piso = 0 if args.sin_piso else filas_publicadas(args.comparar_con)
    if piso:
        log.info("Filas publicadas: %d  ->  filas nuevas: %d", piso, ahora)
        if ahora < piso:
            log.error(
                "El dato nuevo tiene MENOS filas que el publicado. No se "
                "empaqueta: el histórico de Netflix sólo crece, así que esto "
                "es una corrida rota. El dato publicado se queda como está.")
            return 1
        if ahora == piso:
            log.info("Netflix todavía no publicó una semana nueva. Se publica "
                     "igual: el cruce con TMDB sí se mueve (tapas nuevas, "
                     "puntajes), y de ahí salen las imágenes del landing.")
    else:
        log.info("Sin piso de comparación. Filas nuevas: %d", ahora)

    ruta = empaquetar(args.destino)
    log.info("Paquete listo: %s (%d bytes)", ruta, ruta.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
