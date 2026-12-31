"""Módulo Shiny: fila de tarjetas de KPI con variación contra el período anterior.

La variación nunca se comunica sólo con color: cada delta lleva una flecha y el
texto de la comparación, para que el signo se lea sin distinguir verde de rojo.
"""
from __future__ import annotations

from faicons import icon_svg
from shiny import module, reactive, render, ui

from src.i18n import t
from src.metrics import Kpi


@module.ui
def kpis_ui():
    return ui.output_ui("fila")


def _tarjeta(k: Kpi, tk: dict, lang: str):
    if k.direccion == "sube":
        color, flecha = tk["bueno"], "arrow-up"
    elif k.direccion == "baja":
        color, flecha = tk["malo"], "arrow-down"
    elif k.direccion in ("mas", "menos"):
        color = tk["ink2"]
        flecha = "arrow-up" if k.direccion == "mas" else "arrow-down"
    else:
        color, flecha = tk["muted"], "minus"

    delta = ui.div(
        ui.span(
            icon_svg(flecha, height="0.7em"),
            style=f"color:{color};margin-right:.3rem;",
        ),
        ui.span(k.delta_texto, style=f"color:{tk['ink2']};"),
        class_="kpi-delta",
    )

    cuerpo = [
        ui.div(k.valor, class_="kpi-valor"),
        delta,
    ]
    titulo = (
        ui.tooltip(ui.span(k.etiqueta), k.ayuda, placement="top")
        if k.ayuda
        else k.etiqueta
    )
    return ui.value_box(
        titulo,
        ui.div(*cuerpo),
        # Sólo el alto. icon_svg deriva el ancho de la relación del viewBox,
        # que no es cuadrada en varios iconos (users es 1.25, ticket 1.12):
        # pasarle también el ancho los achataba. El tamaño va por parámetro y
        # no por CSS porque icon_svg escribe un estilo inline que gana por
        # especificidad.
        showcase=icon_svg(k.icono, height="1.15rem"),
        # Arriba a la derecha y no al costado: con cinco tarjetas en una fila,
        # el icono lateral se comia el ancho y cortaba el texto de variacion.
        showcase_layout="top right",
        full_screen=False,
        class_="kpi-card",
    )


@module.server
def kpis_server(input, output, session, kpis_calc, tema_calc, lang_calc):
    """`kpis_calc` devuelve la lista de Kpi; `tema_calc`, los tokens de diseño."""

    @render.ui
    @reactive.event(kpis_calc, tema_calc, lang_calc)
    def fila():
        kpis = kpis_calc()
        tk = tema_calc()
        lang = lang_calc()
        if not kpis:
            return ui.div(t("sin_datos", lang), class_="text-muted")
        # Los cinco KPIs tienen la misma jerarquía y van en una sola fila.
        #
        # `layout_columns` no sirve acá: reparte sobre una grilla de 12, y con
        # cinco tarjetas el ancho más chico que entra es 3/12, o sea cuatro por
        # fila y la quinta sola abajo. Leía como si el último KPI fuera de
        # segunda categoría.
        #
        # `layout_column_wrap` con un ancho mínimo arma tantas columnas iguales
        # como entren: cinco en un monitor o un notebook, dos en un celular.
        # 11rem está calculado para que entren las cinco incluso descontando la
        # barra lateral en pantallas de 1366 px, que es lo más común. Por debajo
        # de 576 px bslib apila todo en una columna; `.kpi-fila` lo evita.
        return ui.layout_column_wrap(
            *[_tarjeta(k, tk, lang) for k in kpis],
            width="11rem",
            gap="0.6rem",
            class_="kpi-fila",
            heights_equal="row",
        )
