"""Módulo Shiny: bloque de Insights y Narrativa.

El texto cambia con los filtros. El panel **declara siempre** quién lo escribió:
las reglas deterministas o Gemini. Un tablero que mezcla números calculados con
frases generadas sin distinguirlos es un problema de gobernanza del dato.
"""
from __future__ import annotations

from faicons import icon_svg
from shiny import module, reactive, render, ui

from src import config, narrative
from src.i18n import t


def _lista(titulo: str, items: list[dict], vacio: str, icono: str, tono: str, lang: str):
    """Una de las dos columnas de viñetas, con su puntero de pestaña.

    El puntero va como elemento propio y no embebido en la frase: así se lee
    como lo que es, una guía de navegación, y no compite con el dato.
    """
    if not items:
        cuerpo = [ui.p(vacio, class_="small text-muted mb-0")]
    else:
        # La implicancia va debajo del hallazgo y se ve distinta a propósito:
        # arriba el hecho medido, abajo la lectura. Quien discute el tablero
        # tiene que poder señalar cuál es cuál. Las viñetas que escribe el
        # modelo no la traen, y entonces simplemente no se dibuja.
        cuerpo = [
            ui.tags.li(
                ui.markdown(item["texto"]),
                (ui.div(item["implicancia"], class_="vineta-implica")
                 if item.get("implicancia") else None),
                ui.span(
                    f"{t('ver_pestana', lang)} {t(item['acto'], lang)}",
                    class_="vineta-pestana",
                ),
            )
            for item in items
        ]
        cuerpo = [ui.tags.ul(*cuerpo, class_="vineta-lista")]

    return ui.div(
        ui.div(
            ui.span(icon_svg(icono, height="0.85em"), class_="vineta-icono"),
            ui.span(titulo),
            class_=f"vineta-titulo vineta-{tono}",
        ),
        *cuerpo,
        class_="vineta-bloque",
    )


@module.ui
def narrativa_ui():
    return ui.card(
        ui.card_header(
            ui.div(
                ui.span(
                    icon_svg("lightbulb", height="0.9em"),
                    style="margin-right:.45rem;opacity:.75;",
                ),
                ui.output_text("titulo", inline=True),
                ui.div(ui.output_ui("control"), class_="ms-auto"),
                class_="d-flex align-items-center w-100",
            )
        ),
        ui.output_ui("cuerpo"),
        ui.card_footer(ui.output_ui("pie")),
        full_screen=True,
        class_="narrativa-card",
    )


@module.server
def narrativa_server(input, output, session, hallazgos_calc, lang_calc):
    @render.text
    def titulo():
        return t("narrativa_titulo", lang_calc())

    @render.ui
    def control():
        lang = lang_calc()
        if not config.ia_disponible():
            return ui.tooltip(
                ui.span(
                    icon_svg("robot", height="0.85em"),
                    style="opacity:.4;",
                ),
                t("narrativa_ia_no_disp", lang),
                placement="left",
            )
        return ui.input_switch(
            "usar_llm", t("narrativa_ia", lang), value=False
        )

    @reactive.calc
    def texto_y_fuente():
        h = hallazgos_calc()
        lang = lang_calc()
        usar = bool(input.usar_llm()) if config.ia_disponible() else False
        return narrative.redactar(h, lang, usar_llm=usar)

    @render.ui
    def cuerpo():
        texto, fuente = texto_y_fuente()
        lang = lang_calc()

        # El panel se ve igual con reglas o con IA: dos columnas y el puntero
        # de pestaña como elemento propio. El texto del modelo se parsea a la
        # misma forma que devuelven las reglas; si no tiene la estructura
        # esperada se muestra el markdown tal cual, que es preferible a
        # inventarle una.
        if fuente == narrative.FUENTE_LLM:
            grupos = narrative.vinetas_de_texto(texto, lang)
            if grupos is None:
                return ui.div(ui.markdown(texto), class_="narrativa-texto")
        else:
            grupos = narrative.vinetas(hallazgos_calc(), lang)

        return ui.div(
            ui.layout_columns(
                _lista(
                    t("narrativa_mejor", lang),
                    grupos["mejor"],
                    t("narrativa_sin_mejor", lang),
                    "circle-check",
                    "mejor",
                    lang,
                ),
                _lista(
                    t("narrativa_alerta", lang),
                    grupos["alerta"],
                    t("narrativa_sin_alerta", lang),
                    "triangle-exclamation",
                    "alerta",
                    lang,
                ),
                col_widths={"md": 12, "xl": 6},
                gap="0.8rem",
            ),
            class_="narrativa-texto",
        )

    @render.ui
    def pie():
        _, fuente = texto_y_fuente()
        lang = lang_calc()
        icono = "robot" if fuente == narrative.FUENTE_LLM else "list-check"
        return ui.div(
            ui.span(
                icon_svg(icono, height="0.75em"), style="margin-right:.4rem;opacity:.6;"
            ),
            ui.span(
                f"{t('narrativa_fuente', lang)}: "
                f"{narrative.etiqueta_fuente(fuente, lang)}",
                class_="small text-muted",
            ),
        )
