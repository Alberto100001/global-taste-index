"""Orquestador del ETL.

Se corre solo, sin la app:

    python -m src.etl.pipeline --force

Produce en ``data/processed/``:
    ranking_paises.parquet   Top 10 semanal por país (la espina dorsal)
    ranking_global.parquet   ranking global con horas vistas y vistas
    titulos.parquet          un registro por título, enriquecido con TMDB
    manifest.json            trazabilidad: fuente, URL, hash, filas y hora

El manifest es lo que la app muestra en el panel de calidad. La idea es que
cualquiera pueda auditar de dónde salió cada número sin leer el código.

Dos decisiones heredadas del proyecto anterior, y aprendidas a los golpes:
el manifest se escribe de forma atómica, y dos corridas no pueden pisarse.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
from concurrent import futures
from datetime import datetime, timezone

import pandas as pd

from src import config
from src.etl import match, net
from src.etl.sources import netflix, tmdb

log = logging.getLogger(__name__)


def _guardar(df: pd.DataFrame, destino) -> None:
    df.to_parquet(destino, index=False)
    log.info("escrito %s (%d filas)", destino.name, len(df))


def _escribir_json(destino, datos: dict) -> None:
    """Escribe en un temporal y después renombra.

    En el proyecto anterior, dos corridas simultáneas dejaron el manifest con
    una llave de más y el deploy murió con todos los datos sanos en disco.
    `os.replace` es atómico dentro del mismo volumen: un lector nunca ve media
    escritura.
    """
    temporal = destino.with_suffix(destino.suffix + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, destino)


class ETLEnCurso(RuntimeError):
    """Ya hay otra corrida del ETL sobre esta carpeta."""


@contextlib.contextmanager
def _candado():
    """Impide dos corridas simultáneas sobre los mismos archivos.

    La escritura atómica salva al manifest, pero dos ETL en paralelo igual se
    pisan los parquet y gastan el doble de cuota de TMDB. Se ignora pasada una
    hora, por si una corrida se mata a lo bruto y deja el candado huérfano.
    """
    candado = config.PROCESSED_DIR / ".etl.lock"
    if candado.exists():
        try:
            edad = datetime.now(timezone.utc).timestamp() - candado.stat().st_mtime
            quien = candado.read_text(encoding="utf-8").strip()
        except OSError:
            edad, quien = 0.0, "?"
        if edad < 3600:
            raise ETLEnCurso(
                f"Ya hay un ETL corriendo ({quien}, hace {int(edad)} s). "
                f"Si estás seguro de que no, borrá {candado}"
            )
        log.warning("Candado viejo de %s; se ignora", quien)
        candado.unlink(missing_ok=True)

    candado.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        marca = datetime.now(timezone.utc).isoformat(timespec="seconds")
        os.write(descriptor, f"pid {os.getpid()} · {marca}".encode())
        os.close(descriptor)
        yield
    finally:
        candado.unlink(missing_ok=True)


def _enriquecer_titulos(ranking: pd.DataFrame, limite: int | None) -> tuple[pd.DataFrame, dict]:
    """Un registro por título, con los adjetivos de TMDB.

    Se ordena por frecuencia en los rankings, no alfabéticamente: si hay un
    límite, que se gaste en los títulos que el tablero realmente muestra.
    """
    base = (
        ranking.groupby(["titulo", "categoria"], observed=True)
        .agg(
            apariciones=("puesto", "size"),
            paises=("pais", "nunique"),
            mejor_puesto=("puesto", "min"),
            primera_semana=("semana", "min"),
            ultima_semana=("semana", "max"),
        )
        .reset_index()
        .sort_values("apariciones", ascending=False)
    )

    objetivo = base if limite is None else base.head(limite)
    stats = {"fuente": tmdb.FUENTE, "candidatos": len(base), "intentados": len(objetivo)}

    if not config.tmdb_disponible():
        log.warning("Sin TMDB_API_KEY: los títulos van sin género ni año")
        stats.update({"modo": "sin_credencial", "cruzados": 0, "tasa_cruce": 0.0})
        for col in ("tmdb_id", "anio", "genero_principal", "generos",
                    "idioma_original", "pais_origen", "voto_promedio",
                    "voto_cantidad", "poster_path", "poster_path_en"):
            base[col] = pd.NA
        return base, stats

    # En serie, 400 títulos tardaron 6 minutos: los 12.791 serían más de tres
    # horas, y casi todo ese tiempo es esperar a la red. Con un pool chico baja
    # a minutos. Ocho hilos y no más: TMDB tolera bastante, pero el objetivo es
    # terminar el ETL, no descubrir dónde empieza a cortar.
    enriquecidos: dict[int, dict] = {}
    hechos = 0
    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        pendientes = {
            pool.submit(
                match.cruzar, fila.titulo, fila.categoria,
                int(fila.primera_semana.year),
            ): fila.Index
            for fila in objetivo.itertuples(index=True)
        }
        for fut in futures.as_completed(pendientes):
            hechos += 1
            try:
                det = fut.result()
            except Exception:  # noqa: BLE001
                # Un título que explota no puede llevarse puesto el ETL entero:
                # baja la cobertura, que es un número que el tablero muestra.
                log.exception("Falló el cruce de un título; sigue el resto")
                continue
            if det:
                enriquecidos[pendientes[fut]] = det
            if hechos % 1000 == 0:
                log.info("  cruzando TMDB: %d/%d (%d ok)",
                         hechos, len(objetivo), len(enriquecidos))

    campos = ("tmdb_id", "anio", "genero_principal", "generos", "idioma_original",
              "pais_origen", "voto_promedio", "voto_cantidad", "duracion_min",
              "poster_path", "poster_path_en")
    for col in campos:
        base[col] = pd.Series(
            {idx: det.get(col) for idx, det in enriquecidos.items()}, dtype="object"
        )

    cruzados = len(enriquecidos)
    stats.update({
        "modo": "TMDB",
        "cruzados": cruzados,
        "tasa_cruce": round(cruzados / len(objetivo), 4) if len(objetivo) else 0.0,
    })
    log.info(
        "Enriquecimiento TMDB: %d/%d cruzados (%.1f%%)",
        cruzados, len(objetivo), 100 * stats["tasa_cruce"],
    )
    return base, stats


def run_etl(force: bool = False, limite_tmdb: int | None = None) -> dict:
    """Corre el pipeline completo y devuelve el manifest, uno por vez."""
    with _candado():
        return _correr(force=force, limite_tmdb=limite_tmdb)


def _correr(force: bool = False, limite_tmdb: int | None = None) -> dict:
    inicio = datetime.now(timezone.utc)
    manifest: dict = {
        "generado_en": inicio.isoformat(timespec="seconds"),
        "pasos": {},
        "problemas": [],
    }

    # --- 1. La espina dorsal. Si esto falla, no hay tablero. ---------------
    ranking, meta_paises = netflix.ranking_por_pais()
    manifest["pasos"]["ranking_paises"] = meta_paises
    _guardar(ranking, config.RANKING_PARQUET)

    # --- 2. Las magnitudes. Degradable: sin esto hay orden pero no tamaño. -
    try:
        glob, meta_global = netflix.ranking_global()
        manifest["pasos"]["ranking_global"] = meta_global
        _guardar(glob, config.GLOBAL_PARQUET)
    except net.SourceUnavailable as exc:
        manifest["problemas"].append(f"Ranking global: {exc.motivo}")
        manifest["pasos"]["ranking_global"] = {"degradado": exc.motivo}
        log.warning("Sin ranking global: el tablero pierde las horas vistas")

    # --- 3. Los adjetivos. Degradable por diseño. --------------------------
    titulos, stats = _enriquecer_titulos(ranking, limite_tmdb)
    # Sin esto, la tabla de trazabilidad mostraba "—" en la fecha del cruce:
    # el único paso del ETL cuyo dato no se podía fechar era justamente el que
    # más envejece, porque TMDB sigue editando fichas después del estreno.
    stats["obtenido_en"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest["pasos"]["enriquecimiento"] = stats
    _guardar(titulos, config.TITULOS_PARQUET)

    # --- 4. El predictor. Se reentrena con el dato nuevo. ------------------
    # Si esto no corriera acá, el modelo quedaría congelado mientras los
    # datos avanzan: la pantalla seguiría diciendo "evaluado sobre las 52
    # semanas hasta diciembre" para siempre, y las medias con las que
    # estandariza se irían separando de la realidad. Un número viejo que se
    # presenta como actual es peor que no tenerlo.
    try:
        from src import modelo as _modelo

        entrenado = _modelo.entrenar(ranking)
        if entrenado:
            _modelo.guardar(entrenado)
            manifest["pasos"]["modelo"] = {
                "auc_prueba": entrenado["prueba"]["auc"],
                "accuracy_prueba": entrenado["prueba"]["accuracy"],
                "accuracy_tonta": entrenado["prueba"]["accuracy_tonta"],
                "semanas_prueba": entrenado["prueba"]["semanas"],
            }
        else:
            manifest["problemas"].append("Modelo: no se pudo ajustar")
    except Exception as exc:                      # noqa: BLE001
        # Degradable a propósito: el tablero y la presentación funcionan sin
        # el predictor, y no vale la pena tirar un ETL entero por esto. La
        # vista del modelo avisa sola cuando no hay archivo.
        log.warning("El modelo no se reentrenó: %s", exc)
        manifest["problemas"].append(f"Modelo: {exc}")

    ultima = ranking["semana"].max()
    manifest["resumen"] = {
        "paises": int(ranking["pais"].nunique()),
        "semanas": int(ranking["semana"].nunique()),
        "titulos": int(len(titulos)),
        "rango_semanas": [
            str(ranking["semana"].min().date()),
            str(ultima.date()),
        ],
        "dias_desde_ultima_semana": (
            datetime.now(timezone.utc).date() - ultima.date()
        ).days,
    }
    manifest["duracion_seg"] = round(
        (datetime.now(timezone.utc) - inicio).total_seconds(), 2
    )

    _escribir_json(config.MANIFEST_JSON, manifest)
    log.info("manifest escrito en %s", config.MANIFEST_JSON)
    return manifest


def leer_manifest() -> dict:
    if not config.MANIFEST_JSON.exists():
        return {}
    try:
        return json.loads(config.MANIFEST_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def cargar_ranking() -> pd.DataFrame:
    if not config.RANKING_PARQUET.exists():
        log.info("No hay parquet: se corre el ETL por primera vez")
        run_etl(force=True)
    return pd.read_parquet(config.RANKING_PARQUET)


def cargar_global() -> pd.DataFrame:
    if not config.GLOBAL_PARQUET.exists():
        return pd.DataFrame()
    return pd.read_parquet(config.GLOBAL_PARQUET)


def cargar_titulos() -> pd.DataFrame:
    if not config.TITULOS_PARQUET.exists():
        return pd.DataFrame()
    return pd.read_parquet(config.TITULOS_PARQUET)


def main() -> None:
    parser = argparse.ArgumentParser(description="ETL de global-taste-index")
    parser.add_argument("--force", action="store_true", help="ignora el caché")
    parser.add_argument(
        "--limite-tmdb", type=int, default=None,
        help="cruza sólo los N títulos más frecuentes (para iterar rápido)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s"
    )
    try:
        manifest = run_etl(force=args.force, limite_tmdb=args.limite_tmdb)
    except ETLEnCurso as exc:
        print(f"\n{exc}")
        raise SystemExit(2)

    print("\n=== ETL terminado ===")
    print(json.dumps(manifest.get("resumen", {}), ensure_ascii=False, indent=2))
    enr = manifest.get("pasos", {}).get("enriquecimiento", {})
    if enr:
        print(f"Enriquecimiento: {enr.get('modo')} | cruzados {enr.get('cruzados')}"
              f"/{enr.get('intentados')} | tasa {enr.get('tasa_cruce')}")
    if manifest.get("problemas"):
        print("Problemas:")
        for p in manifest["problemas"]:
            print(f"  - {p}")


if __name__ == "__main__":
    main()
