"""Cruce de los títulos de Netflix contra TMDB.

Netflix no publica ningún identificador: `show_title` es todo lo que hay. El
cruce es por texto, y el texto miente — mayúsculas, acentos, dos puntos,
"Season 2" pegado al nombre, y el mismo título en varios idiomas.

La regla que ordena este módulo: **ante la duda, no se cruza**. Un cruce malo
le pone el género equivocado a un título y contamina todas las lecturas
agregadas; un cruce faltante sólo baja la cobertura, que es un número que el
tablero muestra. Prefiero una cobertura honesta del 70% a un 95% con basura
adentro.
"""
from __future__ import annotations

import logging
import re
import unicodedata

from src.etl.sources import tmdb

log = logging.getLogger(__name__)

# Netflix pega la temporada al título de formas distintas según el idioma de
# origen. Para buscar en TMDB hay que quedarse con el nombre de la serie.
_COLA_TEMPORADA = re.compile(
    r"\s*[:\-–]?\s*(season|temporada|limited series|miniseries|part|parte|"
    r"volume|volumen|vol\.?|book|chapter|series)\s*\d*\s*$",
    re.IGNORECASE,
)
_NO_ALFANUM = re.compile(r"[^a-z0-9]+")
# Netflix desambigua versiones con el idioma entre paréntesis — "Bro (Hindi)",
# "Drishyam (Malayalam)" — y TMDB no lo tiene. Medido: era uno de cada seis
# fallos de cruce en la muestra al azar.
_COLA_IDIOMA = re.compile(r"\s*\((?:[A-Z][a-z]+)\)\s*$")


# Votos mínimos en TMDB para preferir al homónimo del año del debut. Sin piso,
# un corto de 2024 con un voto le ganaba a "The Proposal" (2009, 7.969 votos).
VOTOS_MINIMOS_HOMONIMO = 25


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin acentos y sin puntuación. Para comparar, no para mostrar."""
    if not texto:
        return ""
    plano = unicodedata.normalize("NFKD", str(texto))
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    return _NO_ALFANUM.sub(" ", plano.lower()).strip()


def titulo_de_busqueda(titulo: str) -> str:
    """Saca la cola de temporada para poder buscar la serie en TMDB."""
    crudo = str(titulo or "").strip()
    limpio = _COLA_IDIOMA.sub("", crudo)
    limpio = _COLA_TEMPORADA.sub("", limpio).strip()
    return limpio or crudo


def _coincide(candidato: dict, buscado: str, tipo: str) -> bool:
    """¿Este resultado de TMDB es el mismo título?

    Se aceptan tres formas de ser el mismo: el título localizado, el título
    original, o cualquiera de los dos conteniendo al otro (TMDB a veces agrega
    el subtítulo que Netflix omite, y al revés).
    """
    objetivo = normalizar(buscado)
    if not objetivo:
        return False
    nombres = [
        candidato.get("title" if tipo == "movie" else "name"),
        candidato.get("original_title" if tipo == "movie" else "original_name"),
    ]
    for n in nombres:
        norma = normalizar(n)
        if not norma:
            continue
        if norma == objetivo:
            return True
        # Contención, pero sólo si lo corto no es trivialmente corto: "it"
        # está contenido en media base de datos.
        corto, largo = sorted((norma, objetivo), key=len)
        if len(corto) >= 6 and corto in largo:
            return True
    return False


def _anio_de(candidato: dict, tipo: str) -> int | None:
    """El año de estreno según TMDB, o None si no lo publica."""
    fecha = str(
        candidato.get("release_date" if tipo == "movie" else "first_air_date") or ""
    )
    return int(fecha[:4]) if fecha[:4].isdigit() else None


def _elegir(
    resultados: list[dict], buscado: str, tipo: str, anio_debut: int | None
) -> dict | None:
    """El mejor candidato entre los primeros resultados, o None.

    Dos reglas, en este orden:

    1. **Nada puede estar en el Top 10 antes de estrenarse.** Si TMDB dice que
       salió después de la primera semana en que Netflix lo listó, es otra
       obra con el mismo nombre. Sin esto, 206 títulos llevaban la tapa, el
       género y el país de un homónimo: "Perfect Match", el reality de 2023,
       figuraba como un drama chino. Un candidato sin fecha no se descarta:
       no hay con qué decir que está mal.
    2. **El nombre igual le gana al nombre contenido.** Buscando "Minions", la
       película se prefiere a cualquier otra que lleve la palabra adentro.
    3. **Entre nombres iguales, el estrenado el año del debut.** "ONE PIECE"
       debutó en 2023: es la serie de ese año, no el anime de 1999. Sólo si
       tiene votos suficientes, para no preferir a un homónimo que nadie vio.

    Si no se decide ahí, manda el orden de relevancia de TMDB.
    """
    validos = []
    # Se miran sólo los primeros. Si el título correcto está en el puesto 15,
    # es que la búsqueda falló.
    for c in resultados[:5]:
        if not _coincide(c, buscado, tipo):
            continue
        anio = _anio_de(c, tipo)
        if anio_debut and anio and anio > anio_debut:
            continue
        validos.append(c)
    exactos = [c for c in validos if _mismo_nombre(c, buscado, tipo)]
    for c in exactos:
        if _es_del_debut(c, tipo, anio_debut):
            return c
    return (exactos or validos or [None])[0]


def _mismo_nombre(candidato: dict, buscado: str, tipo: str) -> bool:
    """Igual, no contenido: "Love Is Blind" no es "Love Is Blind: Brazil"."""
    nombres = (
        ("title", "original_title") if tipo == "movie" else ("name", "original_name")
    )
    objetivo = normalizar(buscado)
    return any(normalizar(candidato.get(n)) == objetivo for n in nombres)


def _es_del_debut(candidato: dict, tipo: str, anio_debut: int | None) -> bool:
    return bool(
        anio_debut
        and _anio_de(candidato, tipo) == anio_debut
        and (candidato.get("vote_count") or 0) >= VOTOS_MINIMOS_HOMONIMO
    )


def cruzar(
    titulo: str, categoria: str | None, anio_debut: int | None = None
) -> dict | None:
    """Devuelve el detalle de TMDB para un título de Netflix, o None.

    `categoria` es la que publica Netflix ("Films" / "TV"). Si no se reconoce,
    se prueban las dos superficies: es preferible una llamada de más a perder
    el título.

    `anio_debut` es el año en que el título apareció por primera vez en un
    Top 10. Descarta homónimos posteriores; ver `_elegir`.
    """
    buscado = titulo_de_busqueda(titulo)
    if not buscado:
        return None

    tipo = tmdb.TIPO_TMDB.get(str(categoria or "").strip())
    tipos = [tipo] if tipo else ["movie", "tv"]

    for t in tipos:
        resultados = tmdb.buscar(buscado, tipo=t)
        if not resultados:
            continue
        elegido = _elegir(resultados, buscado, t, anio_debut)
        if anio_debut and any(
            _coincide(c, buscado, t) and (_anio_de(c, t) or 0) > anio_debut
            for c in resultados[:5]
        ) and (elegido is None or _anio_de(elegido, t) != anio_debut):
            # Había un homónimo posterior. TMDB ordena por popularidad del
            # momento, así que el estreno nuevo tapa al que se busca y lo que
            # queda puede ser una tercera obra: "Hunger", la tailandesa de
            # 2023, caía en una de 2012. Se pregunta de nuevo, acotando al
            # año en que debutó.
            del_anio = _elegir(
                tmdb.buscar(buscado, tipo=t, anio=anio_debut), buscado, t, anio_debut
            )
            if del_anio and (elegido is None or (
                _mismo_nombre(del_anio, buscado, t)
                and _es_del_debut(del_anio, t, anio_debut)
            )):
                elegido = del_anio
        if elegido is None:
            continue
        det = tmdb.detalle(elegido["id"], tipo=t)
        if det:
            det["titulo_netflix"] = titulo
            det["coincidencia"] = "exacta"
            det["poster_path_en"] = tmdb.poster_en_ingles(elegido["id"], tipo=t)
            return det
    return None
