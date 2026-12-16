"""Tokens de diseño: superficies, tinta, grilla y paleta categórica.

La paleta de series **no** es el azul marino del CV. Ese azul es el color de la
marca y se usa en el cromado de la interfaz (encabezado, botones, acentos), pero
como color de serie fallaría: dos tonos del mismo azul son indistinguibles para
un lector con deficiencia de visión del color.

Las series usan los tres primeros slots de una paleta categórica validada
(azul, naranja, aqua), que es el conjunto que pasa los umbrales de separación
para todos los pares en modo claro y oscuro. El orden es fijo: el color sigue a
la entidad, no a su posición en el ranking, así que filtrar no repinta las
series que quedan.

El modo oscuro es un conjunto **elegido** de pasos para la superficie oscura, no
una inversión automática de los colores claros.
"""
from __future__ import annotations

# --------------------------------------------------------------------------- #
# Cromado e tinta
# --------------------------------------------------------------------------- #
CLARO = {
    "modo": "claro",
    # Es el fondo real de las tarjetas, medido en el navegador. Importa:
    # los separadores de 2 px entre segmentos apilados se dibujan con este
    # color, así que si no coincide dejan una línea visible en vez de un hueco.
    # La paleta se validó contra #fcfcfb; la diferencia es de un 1% de luminosidad
    # y no mueve ningún resultado de contraste.
    "surface": "#f9f9f7",
    "page": "#f9f9f7",
    "ink": "#0b0b0b",
    "ink2": "#52514e",
    "muted": "#898781",
    "grid": "#e1e0d9",
    "axis": "#c3c2b7",
    "borde": "rgba(11,11,11,0.10)",
    "bueno": "#006300",
    "malo": "#d03b3b",
    # Slots categóricos 1-3 de la paleta validada, modo claro.
    "series": ("#2a78d6", "#eb6834", "#1baf7a"),
    "label_en_relleno": "#ffffff",
    # Rampa secuencial de un solo tono (azul), de claro a oscuro.
    "rampa": [
        "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec",
        "#5598e7", "#3987e5", "#2a78d6", "#256abf", "#1c5cab",
        "#184f95", "#104281", "#0d366b",
    ],
}

OSCURO = {
    "modo": "oscuro",
    # Fondo real de las tarjetas con data-bs-theme="dark" (validada: #1a1a19).
    "surface": "#1d1f21",
    "page": "#0d0d0d",
    "ink": "#f0efec",
    "ink2": "#c3c2b7",
    "muted": "#898781",
    "grid": "#2c2c2a",
    "axis": "#383835",
    "borde": "rgba(255,255,255,0.10)",
    "bueno": "#0ca30c",
    "malo": "#d03b3b",
    # Los mismos tres tonos, escalonados para la superficie oscura.
    "series": ("#3987e5", "#d95926", "#199e70"),
    "label_en_relleno": "#ffffff",
    "rampa": [
        "#0d366b", "#104281", "#184f95", "#1c5cab", "#256abf",
        "#2a78d6", "#3987e5", "#5598e7", "#6da7ec", "#86b6ef",
        "#9ec5f4", "#b7d3f6", "#cde2fb",
    ],
}

# Color de marca, sólo para el cromado de la interfaz.
MARCA_NAVY = "#1F3864"

# Orden fijo de las categorías de contenido. El color sigue a la entidad, no a
# su posición en el ranking: filtrar no repinta lo que queda.
ORDEN_CATEGORIA = ("Films", "TV")
# Lo mismo para la procedencia de un título respecto del país que lo mira.
ORDEN_PROCEDENCIA = ("Local", "Importado", "Sin dato")


def tema(oscuro: bool = False) -> dict:
    return OSCURO if oscuro else CLARO


def _color_fijo(valor: str, orden: tuple[str, ...], tk: dict) -> str:
    try:
        idx = orden.index(valor)
    except ValueError:
        return tk["muted"]
    if idx >= len(tk["series"]):
        return tk["muted"]
    return tk["series"][idx]


def color_categoria(categoria: str, tk: dict) -> str:
    return _color_fijo(categoria, ORDEN_CATEGORIA, tk)


def color_procedencia(procedencia: str, tk: dict) -> str:
    return _color_fijo(procedencia, ORDEN_PROCEDENCIA, tk)


def mapa_categoria(tk: dict) -> dict[str, str]:
    return {c: color_categoria(c, tk) for c in ORDEN_CATEGORIA}


def mapa_procedencia(tk: dict) -> dict[str, str]:
    return {p: color_procedencia(p, tk) for p in ORDEN_PROCEDENCIA}
