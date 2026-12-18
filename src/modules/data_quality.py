"""Módulo Shiny: trazabilidad y cobertura.

Esta pestaña es deliberada, no relleno. Muestra de dónde salió cada número, qué
porcentaje de los títulos pudo enriquecerse y qué cosas el tablero **no** puede
responder. Un panel que sólo muestra lo que salió bien no es auditable.
"""
from __future__ import annotations

import datetime as dt
from email.utils import parsedate_to_datetime

import pandas as pd
from shiny import module, render, ui

from src import config, metrics
from src.i18n import paso_label, t


def _fecha_http(valor) -> dt.date | None:
    """"Tue, 15 Dec 2026 19:55:47 GMT" -> date(2026, 12, 15)."""
    if not valor:
        return None
    try:
        return parsedate_to_datetime(str(valor)).date()
    except (TypeError, ValueError):
        return None


def _fecha_iso(valor) -> str:
    return str(valor)[:10] if valor else "—"


def fuentes_del_manifest(manifest: dict) -> list[tuple[str, dict]]:
    """Los pasos del manifest que son una **fuente**, en orden.

    El ETL anota en el manifest dos clases de paso: los que trajeron dato de
    algún lado (Netflix, TMDB) y los derivados, que lo calculan a partir de lo
    que ya hay. El reentrenamiento del modelo es de los segundos, y llegó al
    manifest con la primera corrida del bot el 2026-12-18.

    La tabla de trazabilidad tiene tres columnas —fuente, filas, obtenido— y
    un paso derivado no tiene ninguna de las tres: salía en producción como
    una fila de tres guiones, en un panel cuyo argumento entero es que cada
    número es rastreable. El modelo tiene su propia vista, con AUC y accuracy.

    El filtro es **por forma y no por nombre**: cualquier paso derivado que el
    ETL agregue más adelante queda afuera sin tocar esto.
    """
    pasos = (manifest or {}).get("pasos") or {}
    return [(clave, paso) for clave, paso in pasos.items()
            if isinstance(paso, dict) and paso.get("fuente")]


@module.ui
def calidad_ui():
    return ui.div(
        ui.card(
            ui.card_header(ui.output_text("titulo")),
            ui.output_ui("intro"),
            ui.output_ui("procedencia"),
            ui.output_ui("tabla_fuentes"),
        ),
        ui.layout_columns(
            ui.card(
                ui.card_header(ui.output_text("titulo_cobertura")),
                ui.output_ui("tabla_cobertura"),
            ),
            ui.card(
                ui.card_header(ui.output_text("titulo_limitaciones")),
                ui.output_ui("limitaciones"),
            ),
            col_widths={"md": 12, "lg": 6},
        ),
        class_="mt-2",
    )


@module.server
def calidad_server(input, output, session, manifest_calc, cobertura_calc, lang_calc,
                   origen_calc=None):
    @render.text
    def titulo():
        return t("calidad_titulo", lang_calc())

    @render.ui
    def procedencia():
        """De dónde salió el dato que está en pantalla.

        No es un detalle de implementación: con el dato publicado aparte, el
        tablero puede estar mostrando el paquete de esta semana o el que viajó
        en el bundle hace un mes, y por fuera se ven iguales. Si cayó al
        bundle, acá dice por qué, con todas las letras.
        """
        if origen_calc is None:
            return None
        origen = origen_calc()
        if origen is None:
            return None
        lang = lang_calc()
        if getattr(origen, "es_remoto", False):
            return ui.p(
                t("origen_remoto", lang, cuando=_fecha_iso(origen.generado_en)),
                class_="small text-muted mb-2",
            )
        if origen.motivo in ("no configurado", "apagado por configuración",
                             "falta el link del archivo"):
            return None  # nada que avisar: nunca hubo dato remoto que traer
        return ui.p(
            ui.tags.strong(t("origen_bundle", lang)), " ", origen.motivo,
            class_="small mb-2 aviso-dato",
        )

    @render.text
    def titulo_cobertura():
        return t("calidad_cobertura", lang_calc())

    @render.text
    def titulo_limitaciones():
        return t("calidad_limitaciones", lang_calc())

    @render.ui
    def intro():
        return ui.p(t("calidad_intro", lang_calc()), class_="small text-muted")

    @render.ui
    def tabla_fuentes():
        lang = lang_calc()
        fuentes = fuentes_del_manifest(manifest_calc())
        if not fuentes:
            return ui.p(t("sin_datos", lang), class_="text-muted")

        filas = []
        for clave, paso in fuentes:
            filas.append(
                ui.tags.tr(
                    ui.tags.td(paso_label(clave, lang)),
                    ui.tags.td(
                        ui.tags.a(
                            paso.get("fuente") or "—",
                            href=paso.get("url") or "#",
                            target="_blank",
                            rel="noopener",
                        )
                        if paso.get("url")
                        else (paso.get("fuente") or "—")
                    ),
                    ui.tags.td(
                        metrics.fmt_entero(paso["filas"], lang)
                        if paso.get("filas") is not None
                        else (
                            metrics.fmt_entero(paso["cruzados"], lang)
                            if paso.get("cruzados") is not None
                            else "—"
                        )
                    ),
                    ui.tags.td(_fecha_iso(paso.get("obtenido_en"))),
                )
            )
        return ui.tags.table(
            ui.tags.thead(
                ui.tags.tr(
                    ui.tags.th(t("col_paso", lang)),
                    ui.tags.th(t("col_fuente", lang)),
                    ui.tags.th(t("col_filas", lang)),
                    ui.tags.th(t("col_obtenido", lang)),
                )
            ),
            ui.tags.tbody(*filas),
            class_="table table-sm tabla-calidad",
        )

    @render.ui
    def tabla_cobertura():
        lang = lang_calc()
        man = manifest_calc()
        enr = (man.get("pasos") or {}).get("enriquecimiento") or {}
        resumen = man.get("resumen") or {}

        def _n(valor):
            """Entero con la convención del idioma, o una raya si no hay dato.

            Estaba escrito como f-string: la cobertura salía "36.4%" con punto
            dentro de un tablero donde todo lo demás usa coma, y los 12.791
            títulos salían "12791". Es la misma función que usa el resto de la
            app; no hay razón para que esta tabla tenga su propio formato.
            """
            return "—" if valor is None else metrics.fmt_entero(valor, lang)

        pares = [
            (t("med_cobertura", lang), metrics.fmt_pct(cobertura_calc(), 1, lang)),
            (t("calidad_candidatos", lang), _n(enr.get("candidatos"))),
            (t("calidad_cruzados", lang),
             f"{_n(enr.get('cruzados'))} / {_n(enr.get('intentados'))}"),
            (t("meta_paises", lang), _n(resumen.get("paises"))),
            (t("meta_semanas", lang), _n(resumen.get("semanas"))),
        ]
        return ui.tags.table(
            ui.tags.thead(
                ui.tags.tr(
                    ui.tags.th(t("col_metrica", lang)),
                    ui.tags.th(t("col_valor", lang)),
                )
            ),
            ui.tags.tbody(
                *[ui.tags.tr(ui.tags.td(k), ui.tags.td(v)) for k, v in pares]
            ),
            class_="table table-sm tabla-calidad",
        )

    @render.ui
    def limitaciones():
        lang = lang_calc()
        avisos = []

        # Primero, si la fuente se atrasó: cambia cómo se lee todo lo demás.
        # Sólo si de verdad se atrasó. En el proyecto anterior bastaba con que
        # el campo existiera, así que el aviso salía siempre y terminaba
        # desgastando a las limitaciones que sí eran ciertas.
        paso = (manifest_calc().get("pasos") or {}).get("ranking_paises") or {}
        publicado = _fecha_http(paso.get("publicado_en"))
        if publicado is not None:
            dias = (dt.date.today() - publicado).days
            if dias > config.SENAL_FUENTE_VIEJA_DIAS:
                avisos.append(
                    t("aviso_fuente_vieja", lang,
                      publicado=publicado.strftime("%d/%m/%Y"), dias=dias)
                )

        avisos += [
            t("aviso_top10", lang),
            t("aviso_solo_netflix", lang),
            t("aviso_indice", lang),
            t("aviso_denominador", lang),
            t("aviso_metodologia", lang),
            t("aviso_cruce", lang),
        ]
        return ui.div(
            *[
                ui.div(
                    ui.span("•", style="margin-right:.5rem;opacity:.5;"),
                    ui.span(a, class_="small text-muted"),
                    class_="mb-2 d-flex",
                )
                for a in avisos
            ],
            class_="mt-1",
        )
