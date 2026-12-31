"""Figuras Plotly con un tema compartido.

Reglas que se aplican en todas:

* **Un solo eje.** Nunca dos escalas en un gráfico. Dos magnitudes distintas
  van en dos gráficos.
* **Orden de color fijo** por entidad: filtrar no repinta las series que
  sobreviven.
* **Leyenda sólo con dos o más series**; con una, el título la nombra.
* **Marcas finas y cromado recesivo**: grilla de un hairline, sin borde, ejes
  apagados.
* **Tooltip siempre**, unificado en las series temporales.
* La tinta de los textos usa tokens de texto, nunca el color de la serie.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src import geo, metrics
from src.i18n import categoria_label, pais_label, t
from src.metrics import _miles, fmt_compacto
from src.theme import FUENTE, ORDEN_CATEGORIA, color_categoria



# --------------------------------------------------------------------------- #
# Base
# --------------------------------------------------------------------------- #
def _base(tk: dict, alto: int = 360, mostrar_leyenda: bool = False) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        height=alto,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FUENTE, size=13, color=tk["ink2"]),
        showlegend=mostrar_leyenda,
        legend=dict(
            # Plotly invierte la leyenda en barras apiladas: se fija al orden
            # de la paleta para que el color siga a la entidad.
            traceorder="normal",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0,
            title_text="",
            font=dict(color=tk["ink2"], size=12.5),
            bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(
            bgcolor=tk["surface"],
            bordercolor=tk["axis"],
            font=dict(family=FUENTE, size=12, color=tk["ink"]),
        ),
        dragmode=False,
    )
    ejes = dict(
        showgrid=True,
        gridcolor=tk["grid"],
        gridwidth=1,
        zeroline=False,
        linecolor=tk["axis"],
        # Escala de presentacion: estas etiquetas se leen en un proyector o en
        # una pantalla compartida, no a 40 cm de un monitor.
        tickfont=dict(color=tk["muted"], size=12.5),
        title_font=dict(color=tk["ink2"], size=12.5),
        automargin=True,
    )
    fig.update_xaxes(**ejes, showline=True)
    fig.update_yaxes(**ejes, showline=False)
    return fig


def vacio(tk: dict, lang: str, alto: int = 360) -> go.Figure:
    fig = _base(tk, alto)
    fig.add_annotation(
        text=t("sin_datos", lang),
        showarrow=False,
        font=dict(family=FUENTE, size=13, color=tk["muted"]),
        xref="paper", yref="paper", x=0.5, y=0.5,
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def _num(serie: pd.Series) -> pd.Series:
    """Serie numérica con NaN en vez de pd.NA.

    Los tipos nullable de pandas (Int64, Float64) llevan `pd.NA`, que no es
    serializable a JSON. shinywidgets manda la figura por ese canal, así que un
    solo `<NA>` tira abajo el gráfico entero con un error que no aparece en la
    página, sólo en el log: la tarjeta queda en blanco para siempre.
    """
    return pd.to_numeric(serie, errors="coerce").astype("float64")


def _transparencia(hex_color: str, alpha: float) -> str:
    """Un color del tema con transparencia, para rellenos.

    Plotly acepta rgba pero el tema guarda hex. Se convierte acá en vez de
    guardar una segunda paleta: dos listas de colores se desincronizan.
    """
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return hex_color
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def metrics_miles(v: float, lang: str) -> str:
    """Tres decimales con la coma del idioma, sin importar `metrics`."""
    texto = f"{v:.3f}"
    return texto.replace(".", ",") if lang == "es" else texto


def _mezclar(a: str, b: str, k: float) -> str:
    """El color que está a `k` (0–1) del camino entre dos hex."""
    pa, pb = (
        [int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)] for c in (a, b)
    )
    return "#%02x%02x%02x" % tuple(
        round(x + (y - x) * k) for x, y in zip(pa, pb)
    )


def _en_rampa(k: float, rampa) -> str:
    """El color de una rampa de N pasos en la posición `k` (0–1)."""
    k = min(1.0, max(0.0, float(k))) * (len(rampa) - 1)
    i = min(int(k), len(rampa) - 2)
    return _mezclar(rampa[i], rampa[i + 1], k - i)


def _tinta_sobre(relleno: str) -> str:
    """Blanco o negro, el que más contraste dé sobre ese relleno.

    Los números sobre las barras celestes del modo oscuro iban siempre en
    blanco: 1,65:1, o sea ilegibles. La tinta la decide el fondo.
    """
    canales = []
    for i in (0, 2, 4):
        c = int(relleno.lstrip("#")[i:i + 2], 16) / 255
        canales.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    luz = 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]
    return "#ffffff" if 1.05 / (luz + 0.05) >= (luz + 0.05) / 0.05 else "#000000"


def _numeros_afuera(fig: go.Figure, tk: dict) -> None:
    """El número de cada barra, siempre afuera, derecho y con tinta de texto.

    Con `textposition="auto"` Plotly lo metía adentro cuando entraba, y si
    entraba justo lo giraba 90°. Afuera se lee igual en todas las barras y no
    depende del color del relleno.

    Con el número escrito al lado de cada barra, las marcas del eje lo dicen
    dos veces, y en un celular se giraban para entrar. Se van.
    """
    fig.update_traces(
        textposition="outside", textangle=0, cliponaxis=False,
        outsidetextfont=dict(color=tk["ink2"], size=12), selector=dict(type="bar"),
    )
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False,
                     rangemode="tozero")
    # Lugar para el número de la barra más larga. En píxeles y no como parte
    # del rango: en una pantalla angosta un 14% del ancho no alcanzaba.
    fig.update_layout(margin=dict(r=52))


def _eje_horas_log(fig: go.Figure, valores: pd.Series, lang: str) -> None:
    """Las marcas del eje de horas, escritas como el resto del tablero.

    El formato de Plotly usa los prefijos del sistema internacional, así que
    mil millones de horas salía "1G" al lado de una tarjeta que dice "1B".
    """
    v = _num(valores).dropna()
    v = v[v > 0]
    if v.empty:
        return
    desde, hasta = int(np.floor(np.log10(v.min()))), int(np.ceil(np.log10(v.max())))
    marcas = [10.0 ** p for p in range(desde, hasta + 1)]
    fig.update_xaxes(
        tickmode="array", tickvals=marcas,
        ticktext=[re.sub(r"[.,]0(?=\D|$)", "", fmt_compacto(m, lang))
                  for m in marcas],
    )


def _sin_gritar(titulo: str) -> str:
    """Un título largo publicado todo en mayúsculas, en altas y bajas.

    "THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH" se llevaba la mitad del ancho
    del gráfico. Los cortos se dejan: "ONE PIECE" se llama así.
    """
    if titulo.isupper() and len(titulo) > 18:
        return re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)?",
                      lambda m: m.group().capitalize(), titulo)
    return titulo


def _recortar(texto: str, largo: int) -> str:
    """Corta en una palabra entera y lo dice con puntos suspensivos.

    Con tres letras de tolerancia: cortar una palabra para ahorrar una letra
    pierde más de lo que gana.
    """
    if len(texto) <= largo + 3:
        return texto
    return texto[:largo].rsplit(" ", 1)[0].rstrip(" :,-–") + "…"


def _nombres_unicos(df: pd.DataFrame, lang: str) -> list[str]:
    """El título, y con su categoría si hay una película y una serie iguales.

    Plotly junta en un renglón todo lo que se llama igual: sin esto las dos
    barras se dibujan una encima de la otra.
    """
    nombres = df["titulo"].astype(str).map(_sin_gritar)
    repetidos = nombres.duplicated(keep=False)
    return [
        f"{n} ({categoria_label(c, lang)})" if r else n
        for n, c, r in zip(nombres, df["categoria"], repetidos)
    ]


def _en_este_orden(fig: go.Figure, nombres: list[str]) -> None:
    """Fija el orden del eje y, de abajo hacia arriba.

    Con más de una traza, Plotly ordena por orden de aparición: primero todas
    las barras de una y después las de la otra. "Moria", con 20,7×, quedaba en
    el medio de la lámina, y la serie de 45 semanas debajo de una de 27.
    """
    nombres = list(nombres)
    fig.update_yaxes(
        categoryorder="array", categoryarray=nombres,
        # En el eje, el nombre recortado; entero, al pasar por encima.
        tickmode="array", tickvals=nombres,
        ticktext=[_recortar(n, 28) for n in nombres],
    )
    fig.update_layout(barmode="overlay")


def _rotular_una_vez(valores) -> list[str]:
    """Deja el nombre sólo la primera vez que aparece; después, vacío.

    Sirve donde varios puntos comparten etiqueta y están cerca: el segundo
    rótulo no agrega nada y tapa al primero.
    """
    visto: set[str] = set()
    salida = []
    for v in valores:
        nombre = str(v)
        salida.append("" if nombre in visto else nombre)
        visto.add(nombre)
    return salida


def _customdata(df: pd.DataFrame, columnas: list[str]):
    """customdata con `None` en los huecos, nunca pd.NA ni NaN.

    customdata viaja como array de objetos, o sea por JSON y no como buffer
    binario, y shinywidgets empaqueta con `allow_nan=False`: ahí dentro tanto
    `pd.NA` (TypeError) como `NaN` (ValueError) matan la sesión entera. `None`
    es lo único que sobrevive, porque se serializa como `null`.
    """
    salida = []
    for _, fila in df[columnas].iterrows():
        salida.append([
            None
            if (v is pd.NA or v is None or (isinstance(v, float) and pd.isna(v)))
            else v
            for v in fila
        ])
    return np.array(salida, dtype=object)


def _categorias_presentes(df: pd.DataFrame, col: str = "categoria") -> list[str]:
    presentes = set(df[col].dropna().unique())
    return [c for c in ORDEN_CATEGORIA if c in presentes]


# --------------------------------------------------------------------------- #
# Medidor
# --------------------------------------------------------------------------- #
def medidor(
    valor,
    titulo: str,
    tk: dict,
    *,
    rango: tuple[float, float],
    referencia=None,
    bandas: list[tuple[float, float, str]] | None = None,
    sufijo: str = "",
    decimales: int = 2,
    lang: str = "es",
) -> go.Figure:
    """Una aguja con su contexto.

    Regla: **ninguna zona de color sale de un umbral de industria inventado.**
    O la referencia es el período anterior, o las bandas son la escala natural
    de la métrica. Una aguja con zona roja arbitraria es decoración que parece
    análisis.
    """
    if valor is None or pd.isna(valor):
        fig = _base(tk, 170)
        fig.add_annotation(
            text=f"{titulo}<br><span style='font-size:11px'>—</span>",
            showarrow=False,
            font=dict(family=FUENTE, size=12, color=tk["muted"]),
            xref="paper", yref="paper", x=0.5, y=0.5,
        )
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return fig

    pasos = [{"range": [d, h], "color": c} for d, h, c in (bandas or [])]

    fig = go.Figure(go.Indicator(**{
        # Sólo el arco. El número y el delta se dibujan como anotaciones en
        # coordenadas de papel: con `mode="gauge+number"`, Plotly fija la
        # posición de la cifra en el primer dibujado y en este tablero la
        # dejaba fuera del recuadro. Una anotación en papel se recalcula.
        "mode": "gauge",
        "value": float(valor),
        "gauge": {
            "axis": {
                "range": list(rango),
                "tickcolor": tk["muted"],
                "tickfont": {"size": 10.5, "color": tk["muted"], "family": FUENTE},
                "tickwidth": 1,
            },
            "bar": {"color": tk["principal"], "thickness": 0.68},
            # La pista gris tiene que verse aunque esté casi vacía: es lo que
            # convierte el valor en proporción. Con fondo transparente, un
            # valor chico queda como una astilla suelta en el aire.
            "bgcolor": tk["grid"],
            "borderwidth": 0,
            "steps": pasos,
        },
        "domain": {"x": [0, 1], "y": [0, 0.86]},
    }))

    hay_delta = (
        referencia is not None
        and not pd.isna(referencia)
        # Un "▲ 0" es ruido con forma de dato: promete un cambio que no hubo.
        and round(float(valor) - float(referencia), decimales) != 0
    )
    fig.add_annotation(
        text=f"{_miles(float(valor), decimales, lang)}{sufijo}",
        showarrow=False, xref="paper", yref="paper",
        x=0.5, y=0.20 if hay_delta else 0.13,
        xanchor="center", yanchor="bottom",
        font=dict(family=FUENTE, size=30, color=tk["ink"]),
    )
    if hay_delta:
        salto = float(valor) - float(referencia)
        fig.add_annotation(
            text=f"{'▲' if salto >= 0 else '▼'} "
                 f"{_miles(abs(salto), decimales, lang)}{sufijo}",
            showarrow=False, xref="paper", yref="paper",
            x=0.5, y=0.04, xanchor="center", yanchor="bottom",
            # Ni verde ni rojo: la única aguja con referencia es la del gusto
            # propio, y que suba no es bueno ni malo.
            font=dict(family=FUENTE, size=12, color=tk["ink2"]),
        )
    fig.update_layout(
        height=190,
        margin=dict(l=12, r=12, t=28, b=4),
        paper_bgcolor="rgba(0,0,0,0)",
        title=dict(text=titulo, x=0.5, xanchor="center", y=0.97, yanchor="top",
                   font=dict(family=FUENTE, size=13, color=tk["ink2"])),
    )
    return fig


# --------------------------------------------------------------------------- #
# Acto 1 — Qué se está viendo
# --------------------------------------------------------------------------- #
def top_global(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    """Barras horizontales del Top 10 global con horas vistas."""
    if df.empty:
        return vacio(tk, lang)

    datos = df.sort_values("horas_vistas", ascending=True).tail(10)
    datos = datos.assign(categoria=datos["tipo"])
    datos["nombre"] = _nombres_unicos(datos, lang)
    presentes = _categorias_presentes(datos)
    fig = _base(tk, 380, mostrar_leyenda=len(presentes) > 1)
    for cat in presentes:
        sub = datos[datos["categoria"] == cat]
        fig.add_bar(
            x=_num(sub["horas_vistas"]),
            y=sub["nombre"],
            orientation="h",
            name=categoria_label(cat, lang),
            marker=dict(color=color_categoria(cat, tk)),
            customdata=_customdata(sub, ["vistas"]),
            hovertemplate=(
                f"<b>%{{y}}</b><br>{t('eje_horas', lang)}: %{{x:,.0f}}"
                f"<br>{t('eje_vistas', lang)}: %{{customdata[0]:,.0f}}<extra></extra>"
            ),
            text=[fmt_compacto(v, lang) for v in sub["horas_vistas"]],
        )
    _en_este_orden(fig, datos["nombre"])
    _numeros_afuera(fig, tk)
    fig.update_yaxes(title_text="", showgrid=False)
    return fig


def lideres_por_pais(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    """En cuántos países fue #1 cada título de la semana.

    Es el gráfico que muestra de un vistazo si el mundo vio lo mismo: una
    barra larguísima y una cola de barras de uno.
    """
    if df.empty:
        return vacio(tk, lang)

    conteo = (
        df.groupby(["titulo", "categoria"], observed=True)
        .agg(paises=("pais", "nunique"))
        .reset_index()
        .sort_values("paises", ascending=True)
        .tail(14)
    )
    conteo["nombre"] = _nombres_unicos(conteo, lang)
    presentes = _categorias_presentes(conteo)
    fig = _base(tk, 380, mostrar_leyenda=len(presentes) > 1)
    for cat in presentes:
        sub = conteo[conteo["categoria"] == cat]
        fig.add_bar(
            x=_num(sub["paises"]),
            y=sub["nombre"],
            orientation="h",
            name=categoria_label(cat, lang),
            marker=dict(color=color_categoria(cat, tk)),
            hovertemplate=f"<b>%{{y}}</b><br>{t('eje_paises', lang)}: %{{x}}<extra></extra>",
            text=sub["paises"].astype(str),
        )
    _en_este_orden(fig, conteo["nombre"])
    _numeros_afuera(fig, tk)
    fig.update_yaxes(title_text="", showgrid=False)
    return fig


# --------------------------------------------------------------------------- #
# Acto 2 — Gusto global y gusto local
# --------------------------------------------------------------------------- #
def ranking_gusto(
    df: pd.DataFrame, tk: dict, lang: str = "es", destacados: set[str] | None = None
) -> go.Figure:
    """Países ordenados por índice de gusto propio.

    Con 93 países no entran todos: se muestran los extremos, que es donde está
    la información, **más los destacados** —el mercado de quien mira y los que
    filtró— aunque caigan en el medio. Argentina es la 47 y no estaba en su
    propio ranking. Cada nombre lleva su puesto: es lo que muestra el salto
    entre la 12 y la 47 sin fingir que son vecinas.
    """
    if df.empty:
        return vacio(tk, lang, 460)

    destacados = {str(p) for p in destacados or ()}
    datos = df.sort_values("indice_local", ascending=False).reset_index(drop=True)
    datos["puesto_pais"] = datos.index + 1
    es_destacado = datos["pais"].astype(str).isin(destacados)
    if len(datos) > 24:
        # Los 12 de arriba y los 12 de abajo. El medio de una distribución
        # ordenada no dice nada que los extremos no digan mejor.
        en_punta = (datos["puesto_pais"] <= 12) | (datos["puesto_pais"] > len(datos) - 12)
        datos = datos[en_punta | es_destacado]
    datos = datos.iloc[::-1]

    colores = [
        tk["foco"] if str(p) in destacados else tk["propio"]
        for p in datos["pais"]
    ]
    nombres = [
        f"<b>{pais_label(p, lang)}  {n}</b>" if str(p) in destacados
        else f"{pais_label(p, lang)}  {n}"
        for p, n in zip(datos["pais"], datos["puesto_pais"])
    ]

    fig = _base(tk, max(360, 20 * len(datos)))
    fig.add_bar(
        x=_num(datos["indice_local"]),
        y=nombres,
        orientation="h",
        marker=dict(color=colores),
        customdata=_customdata(datos, ["semanas"]),
        hovertemplate=(
            f"<b>%{{y}}</b><br>{t('eje_indice', lang)}: %{{x:.3f}}"
            f"<br>{t('eje_semanas', lang)}: %{{customdata[0]}}<extra></extra>"
        ),
    )
    fig.update_xaxes(title_text=t("eje_indice", lang), range=[0, 1])
    fig.update_yaxes(title_text="", showgrid=False, dtick=1)
    return fig


def evolucion_gusto(
    df: pd.DataFrame,
    tk: dict,
    lang: str = "es",
    ventana: int = 8,
    grupo_alto: set[str] | None = None,
) -> go.Figure:
    """Una línea por país: cómo se movió el índice en el tiempo.

    Se suaviza con media móvil porque la serie semanal cruda es ruido: un
    estreno grande mueve el índice de todos los países a la vez y tapa la
    tendencia, que es lo que el gráfico quiere mostrar.
    """
    if df.empty:
        return vacio(tk, lang)

    # Seis líneas distinguibles **sólo** por color es algo que ninguna paleta
    # accesible puede dar. Dos cosas lo arreglan, y ninguna es un color nuevo:
    #
    # 1. El nombre va al final de su línea. El color pasa a ayudar en vez de
    #    cargar con todo, y de paso se lee sin ir y volver a la leyenda.
    # 2. Las líneas se agrupan por familia: los de gusto propio alto en la
    #    familia del violeta, los de gusto bajo en la del gris. Antes de leer un
    #    solo nombre ya se ven dos grupos, que es la mitad del mensaje.
    orden = list(df.groupby("pais", observed=True).groups)
    if grupo_alto:
        altos = [p for p in orden if p in grupo_alto]
        bajos = [p for p in orden if p not in grupo_alto]
    else:
        # Sin grupos (el usuario eligió los países a mano) no hay nada que
        # agrupar: se reparte la rampa entera en el orden en que vienen.
        altos, bajos = orden, []
    lineas = tk["lineas"]
    mitad = len(lineas) // 2
    color_de = {}
    for i, pais in enumerate(altos):
        color_de[pais] = lineas[i % mitad] if bajos else lineas[i % len(lineas)]
    for i, pais in enumerate(bajos):
        color_de[pais] = lineas[mitad + (i % mitad)]

    fig = _base(tk, 380, mostrar_leyenda=False)
    remates = []
    for pais, grupo in df.groupby("pais", observed=True):
        serie = grupo.sort_values("semana")
        suave = serie["indice_local"].rolling(ventana, min_periods=1).mean()
        etiqueta = pais_label(pais, lang)
        fig.add_scatter(
            x=serie["semana"],
            y=_num(suave),
            mode="lines",
            name=etiqueta,
            line=dict(color=color_de[pais], width=2.2),
            hovertemplate=(
                f"<b>{etiqueta}</b><br>%{{x|%d/%m/%Y}}"
                f"<br>{t('eje_indice', lang)}: %{{y:.3f}}<extra></extra>"
            ),
        )
        if len(serie):
            remates.append(
                (float(_num(suave).iloc[-1]), serie["semana"].iloc[-1],
                 etiqueta, color_de[pais])
            )

    # Rotular al final de cada línea sólo sirve si las etiquetas no se pisan, y
    # acá se pisaban: dos países que terminan en 0,41 y 0,43 quedaban uno
    # encima del otro. Se separan con un barrido de arriba hacia abajo que
    # empuja cada etiqueta justo lo necesario para despejar a la anterior.
    # El eje va de 0 a 1 en unos 300 px, así que 0,055 son los ~16 px que
    # ocupa una línea de texto.
    SEPARACION = 0.055
    remates.sort(key=lambda r: r[0], reverse=True)
    posicion = []
    for i, (y, *_resto) in enumerate(remates):
        if i and y > posicion[-1] - SEPARACION:
            y = posicion[-1] - SEPARACION
        posicion.append(y)
    # El empuje es acumulativo: si el grupo entero se fue abajo del eje, se
    # sube en bloque, que mantiene el orden relativo de las líneas.
    if posicion and posicion[-1] < 0.02:
        desfase = 0.02 - posicion[-1]
        posicion = [min(0.98, y + desfase) for y in posicion]

    for y_texto, (y_real, x, etiqueta, color) in zip(posicion, remates):
        fig.add_annotation(
            x=x,
            y=y_texto,
            # El guion lleva el color y el nombre va en tinta: un nombre
            # escrito con el color de una línea fina no llega a leerse.
            text=f" <span style='color:{color}'><b>—</b></span> {etiqueta}",
            showarrow=False,
            xanchor="left",
            yanchor="middle",
            font=dict(family=FUENTE, size=11.5, color=tk["ink2"]),
        )
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title_text=t("eje_semana", lang), tickformat="%m/%Y")
    fig.update_yaxes(title_text=t("eje_indice", lang), range=[0, 1])
    # Las etiquetas viven fuera del área de trazado: sin margen se recortan.
    fig.update_layout(margin=dict(r=118))
    return fig


def cuota_local(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    if df.empty:
        return vacio(tk, lang)

    datos = df.sort_values("cuota_local", ascending=True).tail(20)
    fig = _base(tk, max(320, 20 * len(datos)))
    fig.add_bar(
        x=_num(datos["cuota_local"]),
        y=[pais_label(p, lang) for p in datos["pais"]],
        orientation="h",
        marker=dict(color=tk["propio"]),
        customdata=_customdata(datos, ["cubiertos"]),
        hovertemplate=(
            f"<b>%{{y}}</b><br>{t('eje_cuota', lang)}: %{{x:.1f}}%"
            f"<br>n = %{{customdata[0]:,.0f}}<extra></extra>"
        ),
    )
    fig.update_xaxes(title_text=t("eje_cuota", lang))
    fig.update_yaxes(title_text="", showgrid=False)
    return fig


# --------------------------------------------------------------------------- #
# Acto 3 — Vida de los títulos
# --------------------------------------------------------------------------- #
def permanencia(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    if df.empty:
        return vacio(tk, lang, 420)

    datos = df.sort_values("semanas", ascending=True).tail(18).copy()
    datos["nombre"] = _nombres_unicos(datos, lang)
    fig = _base(tk, 460, mostrar_leyenda=len(_categorias_presentes(datos)) > 1)
    for cat in _categorias_presentes(datos):
        sub = datos[datos["categoria"] == cat]
        fig.add_bar(
            x=_num(sub["semanas"]),
            y=sub["nombre"],
            orientation="h",
            name=categoria_label(cat, lang),
            marker=dict(color=color_categoria(cat, tk)),
            customdata=_customdata(sub, ["paises", "mejor_puesto"]),
            hovertemplate=(
                f"<b>%{{y}}</b><br>{t('eje_semanas', lang)}: %{{x}}"
                f"<br>{t('eje_paises', lang)}: %{{customdata[0]}}"
                f"<br>{t('eje_puesto', lang)}: %{{customdata[1]}}<extra></extra>"
            ),
        )
    _en_este_orden(fig, datos["nombre"])
    fig.update_xaxes(title_text=t("eje_semanas", lang))
    fig.update_yaxes(title_text="", showgrid=False)
    return fig


def alcance_vs_horas(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    """Dispersión: hasta dónde llegó un título contra cuánto se vio.

    La diagonal no se dibuja porque acá no hay punto de equilibrio: son dos
    magnitudes sin relación contable. Lo interesante son los outliers — mucho
    alcance con pocas horas, o al revés.
    """
    if df.empty or "horas_vistas" not in df.columns:
        return vacio(tk, lang)

    datos = df.dropna(subset=["horas_vistas", "alcance"])
    datos = datos[datos["horas_vistas"] > 0]
    if datos.empty:
        return vacio(tk, lang)

    fig = _base(tk, 420, mostrar_leyenda=len(_categorias_presentes(datos)) > 1)
    for cat in _categorias_presentes(datos):
        sub = datos[datos["categoria"] == cat]
        fig.add_scatter(
            x=_num(sub["horas_vistas"]),
            y=_num(sub["alcance"] * 100),
            mode="markers",
            name=categoria_label(cat, lang),
            marker=dict(color=color_categoria(cat, tk), size=8, opacity=0.65,
                        line=dict(width=0)),
            customdata=_customdata(sub, ["titulo"]),
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                f"{t('eje_horas', lang)}: %{{x:,.0f}}"
                f"<br>{t('eje_alcance', lang)}: %{{y:.1f}}%<extra></extra>"
            ),
        )
    fig.update_xaxes(title_text=t("eje_horas", lang), type="log")
    _eje_horas_log(fig, datos["horas_vistas"], lang)
    fig.update_yaxes(title_text=t("eje_alcance", lang), range=[0, 100])
    return fig


# --------------------------------------------------------------------------- #
# Round 4 — "Mesa de catálogo"
# --------------------------------------------------------------------------- #

def afinidad(
    df: pd.DataFrame, tk: dict, lang: str = "es", cuantos: int = 8
) -> go.Figure:
    """Qué títulos sobre- y sub-indexan en un mercado.

    Se dibuja como desvío contra 1, no como barra desde cero: el eje mide
    "veces lo esperable", así que el cero no significa nada y el 1 lo significa
    todo. Una barra que arranca en 1 y se va a la derecha se lee *de más*; a la
    izquierda, *de menos*. Desde cero, un título con afinidad 0,9 se vería como
    una barra casi tan larga como uno con 1,1, que es lo contrario de lo que
    pasa.

    Arriba los que más rinden y abajo los que menos, con el medio recortado:
    la mitad de la lista cae cerca de 1 y no decide nada.
    """
    if df.empty:
        return vacio(tk, lang, 420)

    orden = df.sort_values("afinidad", ascending=False)
    datos = (
        pd.concat([orden.head(cuantos), orden.tail(cuantos)])
        if len(orden) > 2 * cuantos
        else orden
    )
    datos = datos.drop_duplicates("clave").sort_values("afinidad")

    valores = _num(datos["afinidad"]).clip(lower=0.03)
    # El eje es **logarítmico en base 2**, y eso no es un adorno: un múltiplo
    # es multiplicativo. En escala lineal, con un título en ×20 arriba, los
    # que rinden ×0,7 dan barras de dos píxeles y desaparecen justo los casos
    # que hay que mirar. En log2, "la mitad" y "el doble" miden lo mismo para
    # cada lado, que es lo que la métrica quiere decir.
    posicion = np.log2(valores)
    # Ni verde ni rojo. Dos motivos, y el segundo pesa más que el primero:
    # en visión deuteranópica ese par colapsa a dos olivas (1,91:1), y sobre
    # todo, un título que rinde ×0,84 no es un error ni una alerta — es
    # información. El rojo la convertía en un reproche. El signo ya lo lleva
    # la posición respecto del ×1; el color sólo distingue los dos lados, y
    # son los mismos dos que en la lámina 04: violeta, de más.
    colores = [
        tk["propio"] if v >= 1 else tk["comun"] for v in valores.fillna(1.0)
    ]

    fig = _base(tk, max(340, 26 * len(datos)))
    fig.add_bar(
        x=posicion,
        y=list(datos["titulo"]),
        orientation="h",
        marker=dict(color=colores),
        customdata=_customdata(datos, ["semanas_pais", "semanas_total", "afinidad"]),
        hovertemplate=(
            f"<b>%{{y}}</b><br>{t('eje_afinidad', lang)}: %{{customdata[2]:.2f}}×"
            f"<br>{t('af_semanas_aca', lang)}: %{{customdata[0]}}"
            f"<br>{t('af_semanas_mundo', lang)}: %{{customdata[1]}}<extra></extra>"
        ),
    )
    # El eje se rotula en múltiplos, no en logaritmos: nadie lee "2,3" y
    # piensa "cinco veces". El cero del eje es el ×1.
    tope = float(np.nanmax(np.abs(posicion))) if len(posicion) else 1.0
    potencias = [p for p in range(-4, 7) if abs(p) <= tope + 1]
    fig.update_xaxes(
        title_text=t("eje_afinidad", lang),
        tickmode="array",
        tickvals=potencias,
        ticktext=[("×1" if p == 0 else f"×{2.0 ** p:g}") for p in potencias],
        zeroline=True,
        zerolinecolor=tk["ink2"],
        zerolinewidth=1,
    )
    fig.update_yaxes(title_text="", showgrid=False, automargin=True)
    return fig


def mercados_gemelos(
    df: pd.DataFrame, tk: dict, lang: str = "es", cuantos: int = 10
) -> go.Figure:
    """Los mercados cuyo Top 10 más se parece al del mercado en foco."""
    if df.empty:
        return vacio(tk, lang, 360)

    datos = df.head(cuantos).sort_values("solapamiento")
    fig = _base(tk, max(300, 26 * len(datos)))
    fig.add_bar(
        x=_num(datos["solapamiento"]),
        y=[pais_label(p, lang) for p in datos["pais"]],
        orientation="h",
        marker=dict(color=tk["principal"]),
        customdata=_customdata(datos, ["compartidos"]),
        hovertemplate=(
            f"<b>%{{y}}</b><br>{t('eje_solapamiento', lang)}: %{{x:.0f}}%"
            f"<br>{t('mg_compartidos', lang)}: %{{customdata[0]}}<extra></extra>"
        ),
    )
    fig.update_xaxes(title_text=t("eje_solapamiento", lang), ticksuffix="%",
                     range=[0, 100])
    fig.update_yaxes(title_text="", showgrid=False, automargin=True)
    return fig


def curva_de_vida(df: pd.DataFrame, tk: dict, lang: str = "es") -> go.Figure:
    """Cuántos títulos siguen en el Top 10 N semanas después de entrar.

    El eje X no es el calendario: es la edad del título. Es el único gráfico
    del tablero donde el tiempo no corre hacia la derecha en fechas.
    """
    if df.empty:
        return vacio(tk, lang, 340)

    fig = _base(tk, 340)
    fig.add_scatter(
        x=_num(df["semana_de_vida"]),
        y=_num(df["supervivencia"]),
        mode="lines+markers",
        line=dict(color=tk["principal"], width=2.5),
        marker=dict(size=7, color=tk["principal"]),
        fill="tozeroy",
        fillcolor=_transparencia(tk["principal"], 0.12),
        customdata=_customdata(df, ["titulos"]),
        hovertemplate=(
            f"{t('eje_semana_vida', lang)} %{{x}}<br>"
            f"{t('eje_supervivencia', lang)}: %{{y:.0f}}%"
            f"<br>{t('cv_titulos', lang)}: %{{customdata[0]:,}}<extra></extra>"
        ),
    )
    fig.update_xaxes(title_text=t("eje_semana_vida", lang), dtick=1)
    fig.update_yaxes(title_text=t("eje_supervivencia", lang), ticksuffix="%",
                     range=[0, 105])
    return fig


def _etiquetas_paises(pct, total: int, pais: str, lang: str) -> list[str]:
    """Cuántos países, en palabras. Un solo país se nombra."""
    if not total:
        return [f"{v:.0f}%" for v in pct]
    salida = []
    for v in pct:
        n = int(round(v / 100 * total))
        if n <= 1:
            salida.append(t("expl_solo", lang, pais=pais))
        else:
            salida.append(t("expl_n_paises", lang, n=n))
    return salida


def explicacion_indice(
    desglose: pd.DataFrame, tk: dict, lang: str = "es", pais: str = "",
    total_paises: int = 0,
) -> go.Figure:
    """El índice de gusto local, dibujado como la cuenta que es.

    No define: **muestra**. Cada barra es un título del Top 10 del país y
    mide en qué porcentaje de los países del mundo entró ese título. La línea
    punteada es el promedio ponderado de esas barras, y el índice es lo que
    sobra hasta el 100%.

    Es la lámina que contesta "¿qué quiere decir gusto propio alto?" sin usar
    la palabra "ponderado" en el titular: con el Top 10 de Japón delante —
    nueve títulos en el 1% de los países y uno en el 97% — la idea se entiende
    antes de leer la definición.
    """
    if desglose.empty:
        return vacio(tk, lang)

    datos = desglose.sort_values("puesto", ascending=False)
    pct = _num(datos["alcance"]) * 100
    promedio = float(
        (_num(desglose["aporte"]).sum() / _num(desglose["peso"]).sum()) * 100
    )

    # El título que SÍ es global va en gris y los propios en violeta, como en
    # el resto del tablero. No en rojo: el rojo es cromado de marca.
    corte = 50.0
    colores = [tk["comun"] if v >= corte else tk["propio"] for v in pct]

    etiquetas = [
        f"#{int(p)}  {_recortar(_sin_gritar(str(tt)), 40)}"
        for p, tt in zip(datos["puesto"], datos["titulo"])
    ]

    fig = _base(tk, 420)
    fig.add_bar(
        x=pct,
        y=etiquetas,
        orientation="h",
        marker=dict(color=colores),
        # **Países, no porcentajes.** "1%" de 93 países es UN país, y decirlo
        # como porcentaje es más débil que la verdad: ese título no está en
        # ningún otro lado. Y si está en uno solo, ese uno es este país, por
        # construcción — está en su Top 10.
        text=_etiquetas_paises(pct, total_paises, pais, lang),
        textposition="outside",
        outsidetextfont=dict(color=tk["ink2"], size=11),
        hovertemplate="<b>%{y}</b><br>%{x:.1f}%<extra></extra>",
    )
    fig.add_vline(
        x=promedio,
        line=dict(color=tk["muted"], width=1.5, dash="dot"),
    )
    fig.add_annotation(
        x=promedio, y=1.04, xref="x", yref="paper",
        text=t("expl_promedio", lang, pct=f"{promedio:.1f}"),
        showarrow=False, xanchor="left", yanchor="bottom",
        font=dict(color=tk["ink2"], size=11),
    )
    # El rango llega a 126 para que entre la etiqueta "sólo Corea del Sur" al
    # final de la barra, pero las MARCAS se cortan en 100: un porcentaje de
    # países arriba de 100 no existe, y el eje lo estaba dibujando.
    fig.update_xaxes(
        title_text=t("expl_eje", lang), range=[0, 126],
        tickmode="array", tickvals=[0, 20, 40, 60, 80, 100],
        ticksuffix="%", showgrid=True,
    )
    fig.update_yaxes(title_text="", showgrid=False, automargin=True)
    fig.update_layout(margin=dict(l=10, r=20, t=42, b=52))
    return fig


def mapa_de_gusto(
    gusto: pd.DataFrame, tk: dict, lang: str = "es",
    paises_total: list[str] | None = None,
):
    """El índice sobre el mapa de mosaicos: dónde el gusto es propio y dónde no.

    Un mapa responde de un vistazo lo que la escala responde con precisión:
    si lo propio del gusto es cosa de una región o está repartido. Va en la
    portada porque es la lectura que no necesita que nadie explique el eje.

    Era un coroplético y tenía tres problemas. Quince de los 93 países no se
    veían, por chicos o porque Plotly no los dibuja. El color del medio de la
    escala era **el mismo** que el de "sin dato", así que Tailandia y Filipinas
    parecían vacías. Y pintaba de un color cada bando cuando el índice no tiene
    bandos: es una cantidad, y va en un solo tono de menos a más.

    `paises_total` son todos los que hay en los datos: el que no llega al
    ranking se dibuja hueco, que no se confunde con ningún valor.
    """
    if gusto is None or gusto.empty:
        return vacio(tk, lang, alto=460)

    indice = dict(zip(gusto["pais"].astype(str), _num(gusto["indice_local"])))
    casillas = geo.mosaicos(sorted(set(paises_total or []) | set(indice)))
    bajo, alto_ = min(indice.values()), max(indice.values())
    rampa = tk["rampa_propio"]

    def relleno(pais):
        if pais not in indice:
            return None
        return _en_rampa((indice[pais] - bajo) / ((alto_ - bajo) or 1), rampa)

    fig = _base(tk, 460)
    # Sin alto fijo: lo pone la página, que en un celular es la mitad.
    fig.update_layout(height=None, margin=dict(
        l=0, r=0, t=4, b=44,
        # Plotly agrandaba el margen para la escala de color y le sacaba un
        # tercio del alto al mapa.
        autoexpand=False,
    ))
    _dibujar_mosaicos(
        fig, casillas, relleno, tk, lang,
        detalle=lambda p: (
            f"{t('mapa_hover', lang)}: {metrics_miles(indice[p], lang)}"
            if p in indice else t("mapa_sin_dato", lang)
        ),
    )
    # La escala de color necesita una traza que la lleve, aunque los cuadrados
    # sean formas.
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="markers", hoverinfo="skip", showlegend=False,
        marker=dict(
            color=[bajo], cmin=bajo, cmax=alto_, showscale=True,
            colorscale=[[i / (len(rampa) - 1), c] for i, c in enumerate(rampa)],
            colorbar=dict(
                orientation="h", thickness=8, len=0.6, x=0.5, xanchor="center",
                y=0, yanchor="top", outlinewidth=0,
                tickvals=[bajo, alto_],
                ticktext=[
                    f"{t('mapa_menos', lang)} {metrics._miles(bajo, 2, lang)}",
                    f"{metrics._miles(alto_, 2, lang)} {t('mapa_mas', lang)}",
                ],
                tickfont=dict(size=11.5, color=tk["ink2"]),
            ),
        ),
    ))
    return fig


def calibracion(tramos: list, tk: dict, lang: str = "es"):
    """¿Cuando el modelo dice 80%, pasa el 80% de las veces?

    Es el gráfico que más dice de un clasificador y el que menos se muestra.
    La accuracy puede ser buena y las probabilidades estar infladas, y
    entonces cualquier decisión que se tome con el número está sesgada. La
    diagonal es la calibración perfecta; lo que cae por debajo es
    sobreconfianza.
    """
    if not tramos:
        return vacio(tk, lang, 380)

    x = [t["predicho"] * 100 for t in tramos]
    y = [t["observado"] * 100 for t in tramos]
    n = [t["casos"] for t in tramos]

    fig = _base(tk, alto=380)
    fig.add_trace(go.Scatter(
        x=[0, 100], y=[0, 100], mode="lines",
        line=dict(color=tk["axis"], width=1, dash="dash"),
        hoverinfo="skip", showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="markers+lines",
        line=dict(color=tk["principal"], width=2),
        marker=dict(
            size=[max(7, min(26, (c / max(n)) * 26)) for c in n],
            color=tk["principal"],
            line=dict(color=tk["surface"], width=1.5),
        ),
        customdata=n,
        hovertemplate=(
            t("cal_dijo", lang) + ": %{x:.0f}%<br>"
            + t("cal_paso", lang) + ": %{y:.0f}%<br>"
            + "%{customdata:,} " + t("cal_casos", lang) + "<extra></extra>"
        ),
        showlegend=False,
    ))
    fig.update_xaxes(title_text=t("cal_eje_x", lang), range=[0, 100],
                     ticksuffix="%", showgrid=True)
    fig.update_yaxes(title_text=t("cal_eje_y", lang), range=[0, 100],
                     ticksuffix="%", showgrid=True)
    fig.update_layout(margin=dict(l=10, r=20, t=16, b=48))
    return fig


def aciertos_por_semana(historial: list, tk: dict, lang: str = "es"):
    """El tablero de aciertos, semana por semana.

    Un promedio global esconde las semanas malas, y son las que alguien va a
    querer mirar. La línea de abajo es el modelo tonto de esa semana: la
    distancia entre las dos es lo que el modelo agrega de verdad.
    """
    if not historial:
        return vacio(tk, lang, 340)

    df = pd.DataFrame(historial)
    df["semana"] = pd.to_datetime(df["semana"])
    tonto = df[["tasa_base"]].assign(
        t=lambda d: d["tasa_base"].where(d["tasa_base"] > 0.5, 1 - d["tasa_base"])
    )["t"]

    fig = _base(tk, alto=340)
    fig.add_trace(go.Scatter(
        x=df["semana"], y=tonto * 100, mode="lines",
        # `muted` y no `axis`: el color de eje es casi el del fondo y la
        # linea quedaba dibujada pero invisible, con la leyenda diciendo que
        # estaba. Y esta linea es justo la comparacion que da sentido al
        # grafico: sin verla, el otro numero no quiere decir nada.
        line=dict(color=tk["muted"], width=1.5, dash="dot"),
        name=t("acc_tonto", lang),
        hovertemplate="%{y:.1f}%<extra>" + t("acc_tonto", lang) + "</extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["semana"], y=df["accuracy"] * 100, mode="lines",
        line=dict(color=tk["principal"], width=2.5),
        name=t("acc_modelo", lang),
        customdata=df[["aciertos", "casos"]],
        hovertemplate=(
            "%{y:.1f}%<br>%{customdata[0]:,} / %{customdata[1]:,}"
            "<extra>" + t("acc_modelo", lang) + "</extra>"
        ),
    ))
    fig.update_yaxes(title_text="", ticksuffix="%", showgrid=True,
                     range=[40, 100])
    fig.update_xaxes(title_text="", showgrid=False)
    fig.update_layout(
        margin=dict(l=10, r=16, t=16, b=36),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0),
    )
    return fig


def barridos(serie: pd.DataFrame, tk: dict, lang: str = "es"):
    """Cuánto del mundo mira lo mismo, semana a semana.

    Cada punto es el título más visto de esa semana y en qué proporción de
    los países fue número uno. La línea se mueve entre el 25% y el 90%; que
    toque el techo significa que **ningún país** puso otra cosa primero, y
    eso pasó cuatro veces en cinco años y medio.

    El eje llega hasta 100 exactos a propósito: si Plotly eligiera el rango,
    el techo quedaría flotando y los cuatro barridos dejarían de leerse como
    lo que son, un límite alcanzado.
    """
    if serie.empty:
        return vacio(tk, lang, 360)

    plenos = serie[serie["share"] >= 1.0]
    fig = _base(tk, alto=360)

    # Era punteada. El catálogo de errores lo dice derecho: una línea
    # punteada se lee como proyección o como umbral, y esto no es ninguna de
    # las dos: es el techo real, el 100% de los países.
    fig.add_hline(y=100, line=dict(color=tk["axis"], width=1))
    fig.add_trace(go.Scatter(
        x=serie["semana"], y=serie["share"] * 100, mode="lines",
        # Doscientas ochenta y cinco semanas a todo color eran una maraña que
        # tapaba justo lo que el titular anuncia. La serie es el contexto
        # —muestra que el techo casi nunca se toca— así que se retira al
        # fondo y deja los cuatro barridos al frente.
        line=dict(color=tk["comun"], width=1.1),
        customdata=serie[["titulo", "paises", "de"]],
        hovertemplate=(
            "%{customdata[0]}<br>%{customdata[1]:,} / %{customdata[2]:,} "
            + t("barr_paises", lang) + "<extra></extra>"
        ),
        showlegend=False,
    ))
    if not plenos.empty:
        # Una línea fina desde el punto hasta el piso: ancla cada barrido a su
        # fecha. Sin eso hay que seguir la vertical con el ojo hasta el eje.
        for _, f in plenos.iterrows():
            fig.add_shape(type="line", x0=f["semana"], x1=f["semana"],
                          y0=20, y1=f["share"] * 100,
                          line=dict(color=color_categoria(f.get("categoria"), tk),
                                    width=1))
        fig.add_trace(go.Scatter(
            x=plenos["semana"], y=plenos["share"] * 100,
            mode="markers+text",
            # El titular dice "cuatro veces, dos títulos". Nombrarlos en el
            # gráfico cierra la frase sin que haya que pasar el mouse, que en
            # un proyector no existe.
            #
            # Cada título UNA vez: los cuatro barridos son dos títulos que
            # barrieron dos semanas seguidas, así que escribir los cuatro
            # nombres dejaba "Red Notice" encima de "Red Notice", ilegible.
            text=_rotular_una_vez(plenos["titulo"]),
            textposition="top center",
            textfont=dict(color=tk["ink"], size=12.5),
            marker=dict(
                size=15,
                color=([color_categoria(c, tk) for c in plenos["categoria"]]
                       if "categoria" in plenos.columns else tk["principal"]),
                line=dict(color=tk["surface"], width=2)),
            customdata=plenos[["titulo", "de"]],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                + t("barr_pleno", lang) + " %{customdata[1]:,}"
                + "<extra></extra>"
            ),
            showlegend=False,
        ))
    # Hasta 112 y no 104: los nombres de los títulos se escriben encima de
    # los puntos, y a 104 el que toca el techo salía cortado por el borde.
    fig.update_yaxes(title_text="", ticksuffix="%", range=[20, 112],
                     showgrid=True, dtick=20)
    fig.update_xaxes(title_text="", showgrid=False)
    fig.update_layout(margin=dict(l=10, r=18, t=14, b=34))
    return fig


# --------------------------------------------------------------------------- #
# Formas propias de la presentación
#
# El tablero y la presentación no tienen el mismo trabajo. El tablero deja
# explorar: barras ordenadas, todas del mismo color, el ojo recorre y compara.
# La presentación afirma una frase por lámina y el gráfico tiene que
# sostenerla de un vistazo, desde un proyector, en los tres segundos que dura
# la atención de alguien que además está escuchando a quien presenta.
#
# Cinco láminas seguidas traían la misma barra horizontal celeste. Leídas una
# tras otra se confunden entre sí, y ninguna emparejaba su forma con lo que
# decía su titular: la lámina que anunciaba UN título dibujaba catorce barras
# iguales, y la que nombraba a Japón y Serbia pintaba de otro color a
# Argentina. Estas funciones le dan a cada frase la forma que le corresponde.
# --------------------------------------------------------------------------- #
def _dibujar_mosaicos(
    fig: go.Figure, casillas: dict, relleno, tk: dict, lang: str, detalle=None,
) -> None:
    """Los cuadrados, sus siglas y el encuadre. Lo comparten los dos mapas.

    `relleno(pais)` da el color, o None para dejar el cuadrado hueco.
    """
    xs, ys, siglas, tintas, textos = [], [], [], [], []
    for pais, (col, fil) in casillas.items():
        # Negativo: la fila 0 es el norte, y en Plotly el eje y crece
        # hacia arriba. Sin esto el mapa sale dado vuelta.
        x, y = float(col), float(-fil)
        color = relleno(pais)
        fig.add_shape(
            type="rect", layer="below",
            x0=x - 0.46, x1=x + 0.46, y0=y - 0.46, y1=y + 0.46,
            fillcolor=color or "rgba(0,0,0,0)",
            line=dict(width=0) if color else dict(width=1, color=tk["comun"]),
        )
        xs.append(x)
        ys.append(y)
        siglas.append(geo.sigla(pais))
        tintas.append(_tinta_sobre(color) if color else tk["muted"])
        nombre = pais_label(pais, lang)
        textos.append(f"<b>{nombre}</b><br>{detalle(pais)}" if detalle else nombre)
    # La sigla, y con ella el hover: el nombre completo aparece al pasar por
    # encima, que es donde se contesta "¿y este cuál es?".
    #
    # `gti-sigla` no es una tipografía: es la marca con la que el CSS la
    # encuentra para achicarla en un celular. Plotly mide el texto en píxeles
    # fijos y los cuadrados se achican con la pantalla, así que a 375 px las
    # siglas se pisaban entre sí.
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="text", text=siglas, customdata=textos,
        textfont=dict(family=f"{FUENTE}, gti-sigla", size=11, color=tintas),
        textposition="middle center",
        hovertemplate="%{customdata}<extra></extra>",
        showlegend=False, name="",
    ))

    # Acá el cuadrado tiene que ser casi cuadrado: es un mapa, y si se
    # estira deja de parecerse al mundo. Apenas más ancho que alto
    # (`scaleratio` 0,8) para que el mapa llene la lámina en vez de quedar
    # chico en el medio con dos márgenes enormes a los costados.
    cols = [c for c, _ in casillas.values()]
    fils = [f for _, f in casillas.values()]
    x0, x1 = min(cols) - 0.6, max(cols) + 0.6
    y0, y1 = -max(fils) - 0.6, -min(fils) + 0.6
    # Con un filtro chico —LATAM son siete países en cinco columnas por nueve
    # filas— el recorte dejaba un mapa alto y flaco, una columna de cuadrados
    # en el medio de una lámina ancha. Se ensancha el encuadre, centrado,
    # hasta que la proporción vuelva a ser de paisaje: el mapa sigue
    # ocupando lo mismo, pero deja de parecer un error de maquetado.
    minimo = (y1 - y0) * 0.8 * 1.7
    if (x1 - x0) < minimo:
        medio = (x0 + x1) / 2
        x0, x1 = medio - minimo / 2, medio + minimo / 2
    # `constrain="domain"`: para que los cuadrados no se estiren, Plotly achica
    # el área y no agranda el rango. Agrandando el rango, al cambiar de tamaño
    # partía del ya agrandado y el mapa quedaba chico para siempre.
    fig.update_xaxes(visible=False, range=[x0, x1], constrain="domain")
    fig.update_yaxes(visible=False, range=[y0, y1], constrain="domain",
                     scaleanchor="x", scaleratio=0.8)


def mapa_de_mosaicos(
    paises_con: list[str], paises_total: list[str], tk: dict,
    lang: str = "es", alto: int = 400, color: str | None = None,
) -> go.Figure:
    """El planisferio, con un cuadrado igual por país y su sigla adentro.

    `color` es el de los que sí: la lámina pasa el de la categoría del título,
    para que una serie sea ámbar acá también.

    Un coroplético de verdad no servía: Plotly no dibuja Hong Kong,
    Martinica, Guadalupe, Reunión ni Nueva Caledonia, y deja a Maldivas,
    Malta, Bahréin, Singapur y Mauricio en un píxel. Quince de noventa y
    tres invisibles, en la lámina cuyo titular es justamente "64 de 93". Y
    encima Rusia ocuparía cien veces lo que Uruguay, cuando valen igual.

    La primera versión de esto repartía los cuadrados calculando la celda
    desde la latitud y la longitud. Se veía como una mancha —Europa no
    entra en su tamaño real y la mitad terminaba empujada sobre el
    Atlántico— y los cuadrados no decían qué país eran. Ahora las
    posiciones están dibujadas a mano en `src/geo.py` y cada cuadrado lleva
    su sigla ISO.

    **Los cuadrados se dibujan como formas, no como marcadores.** Un
    marcador de Plotly mide un tamaño fijo en píxeles: en una lámina ancha
    quedaban noventa y tres puntitos perdidos en el medio, que es lo que se
    veía en producción. Una forma vive en coordenadas de datos y crece con
    el gráfico, así que el mapa llena la lámina a cualquier tamaño.
    """
    total = [str(p) for p in paises_total]
    if not total:
        return vacio(tk, lang, alto)
    con = {str(p) for p in paises_con}
    casillas = geo.mosaicos(total)
    if not casillas:
        return vacio(tk, lang, alto)

    fig = _base(tk, alto, mostrar_leyenda=True)
    lleno = color or tk["acento"]
    for relleno, clave in ((lleno, "gr_con"), (tk["ausencia"], "gr_sin")):
        # La entrada de leyenda necesita una traza aunque los cuadrados sean
        # formas: va vacía, sólo con el cuadradito del color.
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers", name=t(clave, lang),
            marker=dict(symbol="square", size=13, color=relleno),
            hoverinfo="skip", showlegend=True,
        ))
    _dibujar_mosaicos(
        fig, casillas, lambda p: lleno if p in con else tk["ausencia"], tk, lang,
    )

    # Si el ETL sumara un mercado nuevo, el mapa lo descartaría en silencio:
    # el titular diría "64 de 94" y el dibujo tendría 93 cuadrados, sin un
    # solo error en el camino. Hay un test que lo caza, pero el test corre
    # acá y el dato se actualiza allá. Esto lo dice en pantalla.
    faltan = len(set(total)) - len(casillas)
    if faltan > 0:
        fig.add_annotation(
            x=1, y=0, xref="paper", yref="paper", xanchor="right",
            yanchor="top", showarrow=False,
            text=t("mapa_sin_lugar", lang, n=faltan),
            font=dict(family=FUENTE, size=11, color=tk["malo"]),
        )
    return fig


def grilla_de_paises(
    paises_con: list[str], paises_total: list[str], tk: dict,
    lang: str = "es", alto: int = 360,
) -> go.Figure:
    """Un cuadradito por país: llenos los que tuvieron el título, vacíos el resto.

    "«Bad Day» fue el más visto en 64 de 93 países" es una parte sobre un
    todo, y una barra no dice *sobre cuántos*. Noventa y tres cuadraditos sí:
    se cuentan los que faltan sin leer un número.
    """
    total = [str(p) for p in paises_total]
    if not total:
        return vacio(tk, lang, alto)
    con = {str(p) for p in paises_con}

    # Ancha y baja, como una franja: cuatro filas de 24 cruzan la lámina de
    # lado a lado. Con 16 columnas la grilla salía como un bloque chico en el
    # medio, con un tercio de la lámina vacío a cada lado.
    cols = 24 if len(total) > 60 else 10
    # Leyenda sí: son dos grupos, y distinguirlos sólo por color es
    # exactamente lo que no se puede hacer.
    fig = _base(tk, alto, mostrar_leyenda=True)

    for marcados, color, nombre in (
        (True, tk["acento"], t("gr_con", lang)),
        (False, tk["ausencia"], t("gr_sin", lang)),
    ):
        xs, ys, etiquetas = [], [], []
        for n, pais in enumerate(total):
            if (pais in con) != marcados:
                continue
            xs.append(n % cols)
            # Negativo: la primera fila arriba, que es como se lee.
            ys.append(-(n // cols))
            etiquetas.append(pais_label(pais, lang))
        if not xs:
            continue
        fig.add_scatter(
            x=xs, y=ys, mode="markers", name=nombre, text=etiquetas,
            marker=dict(
                symbol="square", size=30, color=color,
                # El hueco de 2 px entre cuadrados se dibuja con el color de
                # la superficie: un borde propio sería una reja.
                line=dict(width=2, color=tk["surface"]),
            ),
            hovertemplate="<b>%{text}</b><extra></extra>",
        )

    fig.update_xaxes(visible=False, range=[-0.6, cols - 0.4])
    filas = (len(total) - 1) // cols
    # Sin `scaleanchor`: atar la escala vertical a la horizontal obliga a la
    # grilla a ser cuadrada en píxeles y la deja flotando en el medio. Con
    # cuatro filas en 260 px de alto el paso vertical y el horizontal salen
    # casi iguales igual, y la franja ocupa el ancho entero.
    fig.update_yaxes(visible=False, range=[-filas - 0.6, 0.6])
    fig.update_layout(margin=dict(l=8, r=8, t=8, b=8))
    return fig


def enjambre_de_gusto(
    df: pd.DataFrame, tk: dict, lang: str = "es",
    nombrados: list[str] | None = None, alto: int = 360,
    foco: str | None = None,
) -> go.Figure:
    """Los 93 países como puntos sobre el eje del índice, con tres nombrados.

    La barra de esta lámina mostraba 24 países de 93 —doce arriba y doce
    abajo— mientras el titular hablaba de los dos extremos. Tres problemas en
    uno: el gráfico escondía a dos tercios del mundo, el recorte se comía
    justo al mercado de quien mira si caía en el medio, y nada en la imagen
    señalaba a los dos países que el titular nombraba.

    Un punto por país sobre un solo eje los muestra a los noventa y tres, deja
    ver dónde se amontonan —que es el hallazgo de verdad: casi todos cerca de
    la mediana— y nombra sólo a los que la frase menciona.
    """
    if df.empty or "indice_local" not in df.columns:
        return vacio(tk, lang, alto)

    datos = df.dropna(subset=["indice_local"]).copy()
    if datos.empty:
        return vacio(tk, lang, alto)
    nombrados = [str(p) for p in (nombrados or [])]

    # Dispersión vertical determinista: con 93 países sobre un eje hay
    # superposición, y un `random` haría que el gráfico cambiara de forma en
    # cada recarga sin que cambiara un dato.
    orden = datos["indice_local"].rank(method="first").astype(int)
    alturas = [((k * 7) % 11) / 11.0 - 0.5 for k in orden]

    fig = _base(tk, alto)
    es_nombrado = [str(p) in nombrados for p in datos["pais"]]

    # El fondo primero: los que no se nombran, apagados, para que los tres que
    # sí se nombran queden encima y no tapados.
    for destacar in (False, True):
        sel = [k for k, v in enumerate(es_nombrado) if v == destacar]
        if not sel:
            continue
        sub = datos.iloc[sel]
        fig.add_scatter(
            x=_num(sub["indice_local"]),
            y=[alturas[k] for k in sel],
            mode="markers+text" if destacar else "markers",
            text=([pais_label(p, lang) for p in sub["pais"]] if destacar else None),
            textposition="top center",
            textfont=dict(color=tk["ink"], size=13),
            marker=dict(
                size=15 if destacar else 10,
                color=([tk["foco"] if str(p) == foco else tk["propio"]
                        for p in sub["pais"]] if destacar else tk["ausencia"]),
                line=dict(width=2, color=tk["surface"]),
            ),
            customdata=[[pais_label(p, lang)] for p in sub["pais"]],
            hovertemplate=(
                f"<b>%{{customdata[0]}}</b><br>{t('eje_indice', lang)}: "
                f"%{{x:.3f}}<extra></extra>"
            ),
            showlegend=False,
        )

    # La mediana, dicha. Sin ella el enjambre es una nube bonita: se ve que
    # los países se amontonan pero no dónde está el centro, que es contra lo
    # que se mide "mi mercado". Con la línea, cada punto pasa a tener un
    # lado —más propio o más global que la mitad del mundo— y el gráfico
    # afirma algo en vez de sólo mostrar.
    mediana = float(datos["indice_local"].median())
    fig.add_vline(x=mediana, line_width=1, line_color=tk["muted"])
    fig.add_annotation(
        x=mediana, y=1.0, yref="y", xref="x",
        text=t("gr_mediana", lang, v=metrics_miles(mediana, lang)),
        showarrow=False, yanchor="bottom",
        font=dict(color=tk["muted"], size=12),
        bgcolor=tk["surface"], borderpad=3,
    )

    fig.update_xaxes(title_text=t("eje_indice", lang), range=[0, 1])
    # Ajustado al enjambre: la dispersión va de -0,5 a 0,5, así que con
    # [-1,1 , 1,35] los puntos ocupaban menos de la mitad del alto y el
    # gráfico era casi todo aire. Arriba queda sitio para el rótulo de la
    # mediana y los nombres; abajo, apenas el que respira.
    fig.update_yaxes(visible=False, range=[-0.72, 1.15])
    return fig


def afinidad_divergente(
    df: pd.DataFrame, tk: dict, lang: str = "es", alto: int = 360, cuantos: int = 12,
) -> go.Figure:
    """Lo que rinde de más y lo que rinde de menos, a cada lado del 1×.

    La afinidad es una razón contra lo esperable: 1× es "ni más ni menos".
    Dibujarla como barras que arrancan todas en cero, todas del mismo color y
    ordenadas de mayor a menor, convierte una polaridad en un ranking: el ojo
    ve "primero, segundo, tercero" donde el dato dice "de más / de menos", y
    el que rinde de menos —que es la mitad de la frase del titular— quedaba
    abajo de todo, fuera de la pantalla.

    Partiendo en 1× la pregunta se contesta sin leer un número: a la derecha
    lo que rinde de más, a la izquierda lo que rinde de menos.
    """
    if df.empty or "afinidad" not in df.columns:
        return vacio(tk, lang, alto)

    datos = df.dropna(subset=["afinidad"]).copy()
    if datos.empty:
        return vacio(tk, lang, alto)

    # Los extremos de los dos lados, que es lo que la lámina afirma. El medio
    # de una distribución ordenada no agrega nada que las puntas no digan.
    datos = datos.sort_values("afinidad", ascending=False)
    mitad = max(1, cuantos // 2)
    if len(datos) > cuantos:
        datos = pd.concat([datos.head(mitad), datos.tail(mitad)])
    datos = datos.sort_values("afinidad")

    # Log2 de la razón, no la resta. Una afinidad es multiplicativa: 0,5× y
    # 2× están igual de lejos de "lo esperable", uno para abajo y otro para
    # arriba. Restando 1, el primero mide 0,5 y el segundo 1, así que con un
    # 20,7× en la misma lámina los que rinden de menos quedaban como rayitas
    # de un píxel y la mitad del titular no se veía. En log2 cada paso es
    # "el doble" o "la mitad", y los dos lados pesan lo mismo.
    import numpy as np

    razon = _num(datos["afinidad"]).clip(lower=0.03)
    desvio = pd.Series(np.log2(razon.to_numpy()), index=datos.index)
    arriba = desvio >= 0

    fig = _base(tk, alto)
    for positivo, color in ((True, tk["propio"]), (False, tk["comun"])):
        sel = arriba == positivo
        if not sel.any():
            continue
        sub = datos[sel.values]
        fig.add_bar(
            x=desvio[sel.values],
            y=sub["titulo"].astype(str),
            orientation="h",
            marker=dict(color=color),
            width=0.62,
            customdata=[[f"{v:.2g}"] for v in sub["afinidad"]],
            hovertemplate=(
                "<b>%{y}</b><br>%{customdata[0]}×<extra></extra>"
            ),
            showlegend=False,
        )

    _en_este_orden(fig, list(dict.fromkeys(datos["titulo"].astype(str))))

    # La línea del 1×: el punto de referencia, no un umbral. Sólida y
    # discreta, como manda el resto del tablero.
    fig.add_vline(x=0, line_width=1, line_color=tk["ink2"])
    # Las marcas son las potencias de dos, que es lo que el eje mide, pero
    # escritas como las lee quien no sabe qué es un log: "la cuarta parte",
    # "la mitad", "lo esperable", "el doble".
    marcas = [-2, -1, 0, 1, 2, 3, 4, 5]
    coma = "," if lang == "es" else "."
    fig.update_xaxes(
        title_text=t("eje_veces_esperable", lang),
        tickmode="array",
        tickvals=marcas,
        ticktext=[(f"0{coma}25×" if m == -2 else f"0{coma}5×" if m == -1
                   else f"{2 ** m:g}×") for m in marcas],
    )
    fig.update_yaxes(title_text="", showgrid=False)
    return fig
