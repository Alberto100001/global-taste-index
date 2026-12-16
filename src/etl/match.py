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


def cruzar(titulo: str, categoria: str | None) -> dict | None:
    """Devuelve el detalle de TMDB para un título de Netflix, o None.

    `categoria` es la que publica Netflix ("Films" / "TV"). Si no se reconoce,
    se prueban las dos superficies: es preferible una llamada de más a perder
    el título.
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
        # TMDB ordena por relevancia; se recorren sólo los primeros. Si el
        # título correcto está en el puesto 15, es que la búsqueda falló.
        for candidato in resultados[:5]:
            if _coincide(candidato, buscado, t):
                det = tmdb.detalle(candidato["id"], tipo=t)
                if det:
                    det["titulo_netflix"] = titulo
                    det["coincidencia"] = "exacta"
                    return det
    return None
