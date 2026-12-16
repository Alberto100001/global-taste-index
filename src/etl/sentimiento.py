"""Análisis de sentimiento sobre las reseñas, con su propia validación.

Decisiones y por qué:

**Léxico y no modelo entrenado.** VADER es un léxico publicado (Hutto &
Gilbert, 2014) que corre en Python puro, sin descargar pesos ni depender de
una API. Cada puntaje es rastreable hasta las palabras que lo produjeron, lo
que encaja con el resto de la app: se puede auditar.

**Promedio por oración y no sobre el texto entero.** VADER suma intensidad, así
que en una reseña de 1.500 caracteres acumula positividad y casi todo termina
pareciendo entusiasta. Puntuar cada oración y promediar corrige ese sesgo.

**Se valida contra el puntaje del propio reseñador.** 181 de 196 reseñas traen
la nota que les puso su autor. Esa es la verdad de terreno: si el sentimiento
calculado no correlaciona con ella, el análisis no sirve y hay que decirlo. La
app muestra esa correlación en vez de presentar el sentimiento como un hecho.

**Limitación declarada.** El léxico es inglés y las reseñas de TMDB también lo
son mayormente. Sobre texto en español los puntajes no son confiables, y la
app lo dice.
"""
from __future__ import annotations

import logging
import re

import pandas as pd

log = logging.getLogger(__name__)

# Umbrales estándar de VADER para clasificar el compound.
UMBRAL_POSITIVO = 0.05
UMBRAL_NEGATIVO = -0.05

_FIN_ORACION = re.compile(r"(?<=[.!?])\s+")

ETIQUETAS = ("Positivo", "Neutro", "Negativo")


def _analizador():
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    return SentimentIntensityAnalyzer()


def puntuar_texto(texto: str, analizador=None) -> float | None:
    """Compound promedio por oración. None si no hay texto utilizable."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    analizador = analizador or _analizador()

    oraciones = [o.strip() for o in _FIN_ORACION.split(texto) if len(o.strip()) > 3]
    if not oraciones:
        oraciones = [texto.strip()]

    puntajes = [analizador.polarity_scores(o)["compound"] for o in oraciones]
    if not puntajes:
        return None
    return sum(puntajes) / len(puntajes)


def etiquetar(compound) -> str:
    if compound is None or pd.isna(compound):
        return "Sin dato"
    if compound >= UMBRAL_POSITIVO:
        return "Positivo"
    if compound <= UMBRAL_NEGATIVO:
        return "Negativo"
    return "Neutro"


def analizar(df_resenas: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Agrega sentimiento a las reseñas y devuelve (df, metadata de validación)."""
    if df_resenas.empty:
        return df_resenas, {"analizadas": 0}

    analizador = _analizador()
    out = df_resenas.copy()
    out["sentimiento"] = out["texto"].map(
        lambda t: puntuar_texto(t, analizador)
    )
    out["sentimiento_etiqueta"] = out["sentimiento"].map(etiquetar)
    out["oraciones"] = out["texto"].map(
        lambda t: len([o for o in _FIN_ORACION.split(str(t)) if len(o.strip()) > 3])
    )

    # --- Validación contra la nota del propio reseñador --------------------
    con_ambos = out[out["sentimiento"].notna() & out["puntaje"].notna()]
    correlacion = None
    if len(con_ambos) >= 10:
        r = con_ambos["sentimiento"].corr(con_ambos["puntaje"])
        correlacion = None if pd.isna(r) else round(float(r), 3)

    reparto = out["sentimiento_etiqueta"].value_counts()
    meta = {
        "metodo": "VADER (léxico), compound promediado por oración",
        "referencia": "Hutto & Gilbert, 2014",
        "umbrales": {"positivo": UMBRAL_POSITIVO, "negativo": UMBRAL_NEGATIVO},
        "analizadas": int(out["sentimiento"].notna().sum()),
        "total_resenas": int(len(out)),
        "positivas": int(reparto.get("Positivo", 0)),
        "neutras": int(reparto.get("Neutro", 0)),
        "negativas": int(reparto.get("Negativo", 0)),
        "validacion_casos": int(len(con_ambos)),
        "validacion_r": correlacion,
        "limitacion": (
            "El léxico es inglés, igual que la mayoría de las reseñas de TMDB. "
            "Sobre texto en español los puntajes no son confiables."
        ),
    }
    log.info(
        "Sentimiento: %d reseñas, %d+/%d=/%d-, r vs puntaje del autor = %s",
        meta["analizadas"], meta["positivas"], meta["neutras"],
        meta["negativas"], correlacion,
    )
    return out, meta
