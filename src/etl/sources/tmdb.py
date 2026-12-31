"""Enriquecimiento opcional con TMDB: género, año, idioma original y reseñas.

Requiere una API key gratuita (``TMDB_API_KEY`` en ``.env``). Sin key, el
tablero funciona igual: los rankings de Netflix no dependen de esto. Lo único
que se pierde son los adjetivos — género, año, idioma — y el panel de calidad
lo declara en vez de disimularlo.

A diferencia del proyecto anterior, acá hacen falta **las dos** superficies de
TMDB: Netflix mezcla películas y series en la misma tabla, y `/search/movie`
no encuentra una serie. Cada función viene en dos sabores y el tipo sale de la
categoría que publica Netflix.

Soporta las dos formas de credencial:
  * key v3  -> parámetro ``api_key``
  * token v4 (JWT que empieza con ``eyJ``) -> cabecera Bearer

Todo se cachea en disco. Son más de 10.000 títulos: sin caché, cada corrida
gastaría decenas de miles de llamadas para datos que casi no cambian.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from src import config
from src.etl import net

log = logging.getLogger(__name__)

FUENTE = "TMDB - The Movie Database"

# Netflix dice "Films" o "TV"; TMDB dice "movie" o "tv".
TIPO_TMDB = {"Films": "movie", "TV": "tv"}


def _auth() -> tuple[dict[str, str], dict[str, str]]:
    key = config.TMDB_API_KEY
    if key.startswith("eyJ"):
        return {"Authorization": f"Bearer {key}"}, {}
    return {}, {"api_key": key}


def _cache_path(clave: str):
    h = hashlib.sha256(clave.encode("utf-8")).hexdigest()[:24]
    return config.TMDB_CACHE_DIR / f"{h}.json"


def _pedir(
    ruta: str, params: dict[str, Any], clave_cache: str,
    solo: tuple[str, ...] | None = None,
) -> dict | None:
    """GET cacheado contra TMDB. Devuelve None si la llamada falla.

    Que devuelva None y no una excepción es deliberado: una falla de TMDB tiene
    que degradar el enriquecimiento de *un* título, no tumbar el ETL de 14.000.

    `solo` guarda nada más que esos campos: la caché viaja entera en cada
    corrida del bot.
    """
    cache = _cache_path(clave_cache)
    if cache.exists():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            cache.unlink(missing_ok=True)

    headers, auth_params = _auth()
    try:
        payload = net.get_json(
            f"{config.TMDB_BASE_URL}{ruta}",
            params={**params, **auth_params},
            headers=headers,
        )
    except net.SourceUnavailable as exc:
        log.warning("TMDB %s falló: %s", ruta, exc.motivo)
        return None

    if solo:
        payload = {k: payload.get(k) for k in solo}
    cache.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def buscar(titulo: str, tipo: str = "movie", anio: int | None = None) -> list[dict]:
    """Busca por título. `tipo` es "movie" o "tv". Lista vacía si no hay nada."""
    if not config.tmdb_disponible() or not titulo:
        return []
    params: dict[str, Any] = {"query": titulo, "include_adult": "false"}
    if anio:
        # TMDB llama distinto al mismo filtro según la superficie.
        params["primary_release_year" if tipo == "movie" else "first_air_date_year"] = anio
    payload = _pedir(f"/search/{tipo}", params, f"search::{tipo}::{titulo}::{anio}")
    if not payload:
        return []
    return payload.get("results") or []


def detalle(tmdb_id: int, tipo: str = "movie") -> dict | None:
    """Género, año, idioma original, votos y duración, normalizados.

    Las dos superficies de TMDB nombran distinto los mismos hechos
    (`title`/`name`, `release_date`/`first_air_date`), así que acá se unifican
    a un solo vocabulario y el resto del proyecto no se entera de la diferencia.
    """
    if not config.tmdb_disponible():
        return None
    payload = _pedir(f"/{tipo}/{tmdb_id}", {"language": "es-ES"}, f"{tipo}::{tmdb_id}")
    if not payload:
        return None

    es_pelicula = tipo == "movie"
    fecha = (payload.get("release_date" if es_pelicula else "first_air_date") or "").strip()
    anio = int(fecha[:4]) if len(fecha) >= 4 and fecha[:4].isdigit() else None

    generos = [g.get("name") for g in (payload.get("genres") or []) if g.get("name")]
    paises = [
        p.get("iso_3166_1")
        for p in (payload.get("production_countries") or [])
        if p.get("iso_3166_1")
    ] or list(payload.get("origin_country") or [])

    if es_pelicula:
        duracion = payload.get("runtime") or None
    else:
        tiempos = payload.get("episode_run_time") or []
        duracion = tiempos[0] if tiempos else None

    return {
        "tmdb_id": payload.get("id"),
        "tipo": tipo,
        "titulo_tmdb": payload.get("title" if es_pelicula else "name"),
        "titulo_original": payload.get("original_title" if es_pelicula else "original_name"),
        "anio": anio,
        "generos": ", ".join(generos) if generos else None,
        "genero_principal": generos[0] if generos else None,
        "idioma_original": payload.get("original_language"),
        "pais_origen": paises[0] if paises else None,
        "duracion_min": duracion,
        "voto_promedio": payload.get("vote_average") or None,
        "voto_cantidad": payload.get("vote_count") or None,
        "popularidad": payload.get("popularity") or None,
        # Viene en el mismo payload que ya pedimos: no cuesta un request más.
        # Se guarda el path relativo, no la URL: el tamaño de la imagen lo
        # elige quien la muestra (w185 en una ficha, w342 en una lámina).
        "poster_path": payload.get("poster_path") or None,
    }


def poster_en_ingles(tmdb_id: int, tipo: str = "movie") -> str | None:
    """El póster en inglés del mismo título.

    Va en un pedido aparte y no cambiando el idioma de `detalle`: los géneros
    se traducen desde su nombre en castellano, y pedirlos en inglés los
    dejaba sin traducción en toda la app.
    """
    if not config.tmdb_disponible():
        return None
    payload = _pedir(
        f"/{tipo}/{tmdb_id}", {"language": "en-US"},
        f"poster-en::{tipo}::{tmdb_id}", solo=("poster_path",),
    )
    return (payload or {}).get("poster_path") or None


def resenas(tmdb_id: int, tipo: str = "movie", limite: int = 12) -> list[dict]:
    """Reseñas de la comunidad de TMDB.

    Es la pata cualitativa: el ranking dice qué se vio, esto dice qué les
    pareció. Son reseñas de usuarios entusiastas, mayormente en inglés, y no
    una muestra representativa de ningún país: el tablero lo declara.
    """
    if not config.tmdb_disponible():
        return []
    payload = _pedir(
        f"/{tipo}/{tmdb_id}/reviews",
        {"language": "en-US"},
        f"reviews::{tipo}::{tmdb_id}",
    )
    if not payload:
        return []

    salida: list[dict] = []
    for r in (payload.get("results") or [])[:limite]:
        detalles = r.get("author_details") or {}
        texto = (r.get("content") or "").strip()
        if not texto:
            continue
        salida.append(
            {
                "tmdb_id": tmdb_id,
                "tipo": tipo,
                "autor": r.get("author") or detalles.get("username") or "anónimo",
                "puntaje": detalles.get("rating"),
                "texto": texto,
                "caracteres": len(texto),
                "fecha": (r.get("created_at") or "")[:10],
                "url": r.get("url"),
            }
        )
    return salida
