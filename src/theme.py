"""El sistema de diseño: tipografía, superficies, tinta y paleta.

**Este archivo es la única fuente.** Antes había dos: Bootstrap recibía
`MARCA_NAVY` como `primary` y los gráficos usaban su propia paleta de series,
así que la interfaz y los datos mostraban dos azules distintos —#1F3864 y
#2a78d6, a 2,63:1 de distancia— uno al lado del otro en la misma pantalla.
Ahora `app.py` arma el tema de Bootstrap desde acá.

Lo mismo con la tipografía: estaba declarada como string en `charts.py` y
otra vez en `app.py`. Dos copias que alguien iba a desincronizar. Es `FUENTE`.

## Por qué estos colores y no otros

La paleta anterior **separaba por tono y no por luminosidad**. Sus tres
colores de serie tenían contraste parecido contra el fondo —4,19, 3,04 y
2,67— así que al sacarles el tono se juntaban: azul y naranja, que es el par
que se recomienda para daltonismo, rendía apenas **1,62:1** en visión
deuteranópica. El par no estaba mal elegido; estaba mal escalonado.

Esta paleta escalona en claridad. Mismo par —un navy profundo y un ámbar
cálido— pero a distinta altura, y el mismo test da **2,69:1**.

El ámbar reemplaza al naranja #eb6834, que era un naranja de alerta usado
como color categórico: pintaba "Series" del color con el que el resto de la
interfaz dice "mirá esto".

`MARCA_NAVY` no cambia. En una búsqueda laboral, que el CV, el panel de
vacantes y el portafolio compartan un color vale más que la originalidad.

## Umbrales

- Texto: 4,5:1 contra su superficie (WCAG AA).
- Relleno de dato: 3:1 contra la superficie, salvo `ausencia`, que es
  deliberadamente pálido —la falta de dato no tiene que competir con el dato—
  y se apoya en separarse de las otras series, no del fondo.
- Cualquier par de colores que aparezca junto: 1,8:1 después de simular
  deuteranopia.

## Un color, un significado

Hasta el 2026-12-30 el ámbar quería decir "serie" en un gráfico, "gusto
propio" en otro, "rinde de más" en la lámina 04 y "rinde de menos" en el
tablero. El mismo color con cuatro sentidos obliga a releer cada leyenda.

- `principal` (azul) y `acento` (ámbar): **película y serie**. El azul es
  además la tinta por defecto de un gráfico de una sola serie.
- `propio` (violeta): **cuánto es de acá y no del mundo** — el índice, lo que
  rinde de más, lo que se produce en casa. `comun` (gris) es el otro extremo.
- `foco`: **lo que se está señalando**, casi siempre el mercado elegido.

`tests/test_etl.py` verifica los tres. Si alguien toca un color y rompe un
umbral, falla el test, que es la única manera de que esto no se desarme en el
próximo rediseño.
"""
from __future__ import annotations

# El stack tipográfico, en un solo lugar. Inter está declarada primero pero
# **no se carga**: no hay `@font-face` ni `www/`, así que hoy cae al segundo
# o tercer lugar según el sistema. Auto-alojarla exige descargar archivos y
# es decisión de Alberto; mientras tanto el stack está ordenado para que el
# salto entre plataformas sea el menor posible.
FUENTE = "Inter, 'Segoe UI', Roboto, system-ui, -apple-system, sans-serif"

# El azul de marca. Viene del generador de CV (`generar-cv.ps1`, RGB 31/56/100)
# y se usa en el cromado: banda, botones, foco. Como color de serie fallaría,
# porque dos tonos del mismo azul no se distinguen sin visión del color.
MARCA_NAVY = "#1F3864"

CLARO = {
    "modo": "claro",
    # Fondo real de las tarjetas, medido en el navegador. Importa: los
    # separadores de 2 px entre segmentos apilados se dibujan con este color,
    # así que si no coincide dejan una línea visible en vez de un hueco.
    "surface": "#f9f9f7",
    "page": "#f9f9f7",
    "ink": "#0b0b0b",       # 18,67:1
    "ink2": "#52514e",      #  7,53:1
    # Era #898781, con 3,41:1: fallaba AA para texto normal, y es el color de
    # las etiquetas de eje, los pies de ficha y los subtítulos.
    "muted": "#6F6D67",     #  4,91:1
    "grid": "#e1e0d9",
    "axis": "#c3c2b7",
    "borde": "rgba(11,11,11,0.10)",
    "bueno": "#1F6B3A",     #  6,18:1
    "malo": "#B4352F",      #  5,71:1
    # Categóricas. El tercer slot es la ausencia de dato y tiene nombre propio
    # abajo: antes era un verde que salía de ser el tercero de una tupla, el
    # mismo verde con el que los KPIs dicen "bueno".
    "series": ("#1F4E8C", "#C27C21", "#C4C1B9"),
    "principal": "#1F4E8C",  # 7,88:1
    "acento": "#C27C21",     # 3,21:1
    "ausencia": "#C4C1B9",   # 1,71:1 a propósito; ver el docstring
    # Seis líneas distinguibles sólo por color es algo que ninguna paleta
    # accesible puede dar. Por eso el multilínea rotula al final de cada línea
    # y además agrupa: los tres primeros tonos son la familia de `propio` y
    # los tres últimos la de `comun`, así "los violetas" y "los grises" se
    # leen como dos grupos antes de leer un solo nombre.
    "lineas": ("#3E1F78", "#6B3FB0", "#9A78D0",
               "#3F3E3A", "#6F6D67", "#918F88"),
    "propio": "#6B3FB0",     # 6,72:1
    "comun": "#8C8A84",      # 3,27:1
    "foco": "#0b0b0b",
    # De "ve lo mismo que el mundo" a "ve lo que no ve nadie". Un solo tono:
    # el índice es una cantidad, no dos bandos.
    "rampa_propio": ("#E9E2F7", "#C9B6EA", "#9A78D0", "#6B3FB0", "#3E1F78"),
    "rojo": "#E50914",   #  4,55:1
}

OSCURO = {
    "modo": "oscuro",
    # Fondo real de las tarjetas con data-bs-theme="dark" (medido: #1a1a19).
    "surface": "#1d1f21",
    "page": "#0d0d0d",
    "ink": "#f0efec",       # 14,38:1
    "ink2": "#c3c2b7",      #  9,23:1
    "muted": "#A4A199",     #  6,41:1
    "grid": "#2c2c2a",
    "axis": "#383835",
    "borde": "rgba(255,255,255,0.10)",
    "bueno": "#49B06B",     #  6,07:1
    "malo": "#E0685F",      #  4,97:1
    # No es una inversión automática: el escalonado se eligió de nuevo contra
    # la superficie oscura, donde el ámbar sube y el navy se aclara más.
    "series": ("#A8CDF5", "#9A631C", "#55524C"),
    "principal": "#A8CDF5",  # 10,01:1
    "acento": "#9A631C",     #  3,29:1
    "ausencia": "#55524C",   #  2,12:1 a propósito
    "lineas": ("#E3D6FF", "#B79CF2", "#8F74D6",
               "#E4E2DA", "#ABA89F", "#7F7D77"),
    "propio": "#B79CF2",     #  7,13:1
    "comun": "#7F7D77",      #  4,02:1
    "foco": "#f0efec",
    "rampa_propio": ("#40365F", "#5F4C96", "#8C70D2", "#B79CF2", "#E6DBFF"),
    "rojo": "#F6464F",   #  4,65:1
}

# Orden fijo de las categorías de contenido. El color sigue a la entidad, no a
# su posición en el ranking: filtrar no repinta lo que queda.
# ---------------------------------------------------------------------- #
# El rojo del dominio
#
# `#E50914` es el rojo de Netflix, y la fuente de todo este tablero es el Top
# 10 que Netflix publica. Usarlo dice de qué se habla antes de leer una
# palabra.
#
# **Es cromado, no dato, y eso no es gusto: está medido.** Contra el ámbar de
# `acento` da 1,25:1 en visión deuteranópica — dos barras rojo/ámbar serían la
# misma barra. Así que el rojo vive en el membrete, los filetes y la
# numeración de las láminas, y no entra nunca a `series` ni a `lineas`.
#
# Sobre el navy de la banda da 2,42:1, así que tampoco es texto ahí: va como
# bloque sólido con texto blanco encima (4,79:1).
#
# El tono cambia por modo porque el de Netflix sólo alcanza 3,45:1 contra el
# fondo oscuro: ahí se aclara a #F6464F, que da 4,65:1.
# ---------------------------------------------------------------------- #
MARCA_ROJO = "#E50914"

AUTOR = "Alberto Franco Prusza"



# ---------------------------------------------------------------------- #
# Las medidas de una lámina
#
# La presentación se dibuja DOS veces: en pantalla, con las clases `.lam-*`
# dentro de Bootstrap, y en el archivo descargado, con su propia hoja
# autocontenida. Son dos DOM distintos y no pueden compartir selectores.
#
# Lo que sí tienen que compartir son las MEDIDAS, o la misma pieza se ve
# distinta según de dónde salga. Ya pasó: al subir la chapa de borrador a
# 11 px se arregló la de pantalla y la del archivo quedó en 9,3.
#
# Acá están los números que los dos lados leen. Cambiar uno cambia las dos
# piezas; es la única forma de que no deriven.
# ---------------------------------------------------------------------- #
LAMINA = {
    "titular_size": "2rem",
    "titular_peso": "350",
    "titular_interlinea": "1.26",
    "titular_tracking": "-.022em",
    "rotulo_size": ".72rem",
    "rotulo_tracking": ".12em",
    "pie_size": ".95rem",
    "pie_interlinea": "1.6",
    "puntos_size": "1.12rem",
    "membrete_size": ".7rem",
    "chapa_size": ".69rem",      # 11 px: en mayúsculas con tracking, .6rem
    "chapa_tracking": ".09em",   # (9,6 px) queda abajo del piso legible
    "tapa_ancho": "72px",
    "tapa_alto": "108px",
    "ficha_dato_size": "1.5rem",
}

ORDEN_CATEGORIA = ("Films", "TV")


def tema(oscuro: bool = False) -> dict:
    return OSCURO if oscuro else CLARO


def _color_fijo(valor: str, orden: tuple[str, ...], tk: dict) -> str:
    try:
        idx = orden.index(valor)
    except ValueError:
        return tk["ausencia"]
    if idx >= len(tk["series"]):
        return tk["ausencia"]
    return tk["series"][idx]


def color_categoria(categoria: str, tk: dict) -> str:
    return _color_fijo(categoria, ORDEN_CATEGORIA, tk)
