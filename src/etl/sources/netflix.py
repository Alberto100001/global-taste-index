"""Top 10 oficial de Netflix: la espina dorsal del proyecto.

Netflix publica tres TSV abiertos en Tudum. No es scraping — es el dato de la
empresa, con su propia definición de "vistas", y por eso es la única fuente que
necesita el tablero para contar su historia:

    all-weeks-countries.tsv   94 países × 285 semanas × Top 10
    all-weeks-global.tsv      ranking global CON horas vistas y vistas
    most-popular.tsv          el histórico de los primeros 91 días

La elección de diseño que ordena todo el proyecto está acá: **una sola fuente
define el grano, el reloj y la geografía**. El país es una columna, no una
segunda fuente que hay que salir a empatar. TMDB entra después y sólo agrega
adjetivos (género, año, idioma original); si TMDB falla, el tablero sigue
contando exactamente la misma historia.
"""
from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone

import pandas as pd

from src import config
from src.etl import net

log = logging.getLogger(__name__)

FUENTE = "Netflix Tudum - Top 10 oficial"

# Netflix usa "N/A" para la temporada de las películas. Dejarlo como texto
# ensucia cualquier agrupación, así que entra como nulo de verdad.
_NULOS = {"N/A", "", "-"}


def _descargar_tsv(url: str) -> tuple[list[dict], dict]:
    """Baja un TSV y devuelve (filas, metadatos de trazabilidad)."""
    resp = net.get(url)
    crudo = resp.content
    # El hash va al manifest: permite demostrar que dos corridas distintas
    # leyeron exactamente el mismo archivo, sin guardar los 33 MB.
    meta = {
        "fuente": FUENTE,
        "url": url,
        "bytes": len(crudo),
        "sha256": net.sha256_bytes(crudo)[:16],
        "obtenido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "publicado_en": resp.headers.get("Last-Modified"),
    }
    texto = crudo.decode("utf-8-sig")
    filas = list(csv.DictReader(io.StringIO(texto), delimiter="\t"))
    meta["filas"] = len(filas)
    return filas, meta


def _limpiar(valor: str | None) -> str | None:
    if valor is None:
        return None
    v = valor.strip()
    return None if v in _NULOS else v


def _clave_titulo(show: str | None, temporada: str | None) -> str:
    """Identidad de un título a través de países y semanas.

    Netflix no publica un id: el par (show_title, season_title) es lo único
    estable que hay. Se normaliza a minúsculas porque el mismo título aparece
    con capitalización distinta entre semanas.
    """
    # Ojo con `or`: las películas no tienen temporada y pandas las deja en
    # NaN, que es un float y además es *verdadero*. `temporada or ""` no la
    # atrapa y revienta con AttributeError. Hay que preguntar por nulo.
    base = "" if pd.isna(show) else str(show).strip().lower()
    temp = "" if pd.isna(temporada) else str(temporada).strip().lower()
    return f"{base}||{temp}"


def ranking_por_pais() -> tuple[pd.DataFrame, dict]:
    """Top 10 semanal por país. Es la tabla principal del proyecto."""
    filas, meta = _descargar_tsv(config.NETFLIX_PAISES_TSV)

    registros = []
    for f in filas:
        semana = _limpiar(f.get("week"))
        pais = _limpiar(f.get("country_name"))
        iso = _limpiar(f.get("country_iso2"))
        show = _limpiar(f.get("show_title"))
        if not (semana and pais and show):
            # Una fila sin semana, país o título no es un dato incompleto:
            # es una fila que no significa nada. Se descarta y se cuenta.
            continue
        registros.append(
            {
                "semana": semana,
                "pais": pais,
                "pais_iso2": iso,
                "categoria": _limpiar(f.get("category")),
                "puesto": f.get("weekly_rank"),
                "titulo": show,
                "temporada": _limpiar(f.get("season_title")),
                "semanas_en_top10": f.get("cumulative_weeks_in_top_10"),
            }
        )

    df = pd.DataFrame.from_records(registros)
    if df.empty:
        meta["descartadas"] = len(filas)
        return df, meta

    df["semana"] = pd.to_datetime(df["semana"], errors="coerce")
    df["puesto"] = pd.to_numeric(df["puesto"], errors="coerce").astype("Int16")
    df["semanas_en_top10"] = pd.to_numeric(
        df["semanas_en_top10"], errors="coerce"
    ).astype("Int16")
    df = df.dropna(subset=["semana", "puesto"])
    df["clave"] = [
        _clave_titulo(t, s) for t, s in zip(df["titulo"], df["temporada"])
    ]
    for col in ("pais", "pais_iso2", "categoria", "titulo", "temporada", "clave"):
        df[col] = df[col].astype("string")

    meta.update(
        {
            "descartadas": len(filas) - len(df),
            "paises": int(df["pais"].nunique()),
            "semanas": int(df["semana"].nunique()),
            "titulos": int(df["clave"].nunique()),
            "desde": str(df["semana"].min().date()),
            "hasta": str(df["semana"].max().date()),
        }
    )
    log.info(
        "Netflix por país: %d filas, %d países, %d semanas (%s → %s)",
        len(df), meta["paises"], meta["semanas"], meta["desde"], meta["hasta"],
    )
    return df, meta


def ranking_global() -> tuple[pd.DataFrame, dict]:
    """Ranking global semanal. Es el único archivo con magnitudes reales.

    Los rankings por país dan un orden (1 a 10); esta tabla da horas vistas y
    vistas. Sin ella el tablero sólo podría decir "primero" y nunca "cuánto".
    """
    filas, meta = _descargar_tsv(config.NETFLIX_GLOBAL_TSV)

    registros = []
    for f in filas:
        semana = _limpiar(f.get("week"))
        show = _limpiar(f.get("show_title"))
        if not (semana and show):
            continue
        registros.append(
            {
                "semana": semana,
                # Acá la categoría viene desagregada por idioma
                # ("Films (English)", "TV (Non-English)").
                "categoria": _limpiar(f.get("category")),
                "puesto": f.get("weekly_rank"),
                "titulo": show,
                "temporada": _limpiar(f.get("season_title")),
                "horas_vistas": f.get("weekly_hours_viewed"),
                "vistas": f.get("weekly_views"),
                "duracion_h": f.get("runtime"),
                "semanas_en_top10": f.get("cumulative_weeks_in_top_10"),
            }
        )

    df = pd.DataFrame.from_records(registros)
    if df.empty:
        meta["descartadas"] = len(filas)
        return df, meta

    df["semana"] = pd.to_datetime(df["semana"], errors="coerce")
    for col, tipo in (
        ("puesto", "Int16"),
        ("semanas_en_top10", "Int16"),
        ("horas_vistas", "Int64"),
        ("vistas", "Int64"),
    ):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(tipo)
    df["duracion_h"] = pd.to_numeric(df["duracion_h"], errors="coerce")
    df = df.dropna(subset=["semana", "puesto"])
    df["clave"] = [
        _clave_titulo(t, s) for t, s in zip(df["titulo"], df["temporada"])
    ]
    # "Films (English)" -> tipo "Films", idioma "English". Son dos hechos
    # distintos pegados en una columna.
    partes = df["categoria"].str.extract(r"^(?P<tipo>\w+)(?:\s+\((?P<idioma>[^)]+)\))?")
    df["tipo"] = partes["tipo"].astype("string")
    df["idioma_categoria"] = partes["idioma"].astype("string")
    for col in ("categoria", "titulo", "temporada", "clave"):
        df[col] = df[col].astype("string")

    meta.update(
        {
            "descartadas": len(filas) - len(df),
            "semanas": int(df["semana"].nunique()),
            "titulos": int(df["clave"].nunique()),
            "horas_totales": int(df["horas_vistas"].sum(skipna=True)),
            "desde": str(df["semana"].min().date()),
            "hasta": str(df["semana"].max().date()),
        }
    )
    log.info(
        "Netflix global: %d filas, %d semanas, %s horas acumuladas",
        len(df), meta["semanas"], f"{meta['horas_totales']:,}",
    )
    return df, meta
