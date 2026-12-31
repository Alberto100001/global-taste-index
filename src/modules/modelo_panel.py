"""La vista del predictor: qué predice, cuánto acierta, y por qué.

**Qué muestra, en este orden.** Primero lo que el modelo dice de la semana
en curso, que es lo único vivo. Después cuánto acierta, siempre contra el
modelo tonto, porque "73,9%" sin "59,9% al lado" no quiere decir nada.
Después cómo le fue semana por semana, que es donde se ven las malas. Y al
final la tabla de coeficientes con sus p-valores, para quien quiera
discutir el modelo y no sólo el resultado.

**Lo que NO hace: entrenar.** El ajuste corre offline con
`python -m src.modelo` y deja todo en `data/processed/modelo.json`. Acá se
lee ese archivo y se multiplica. Entrenar medio millón de filas al levantar
la app reventaría el plan gratuito, y el modelo no cambia entre visitas:
cambia cuando corre el ETL.
"""

from __future__ import annotations

import pandas as pd
from shiny import module, reactive, render, ui
from shinywidgets import output_widget, render_plotly

from src import charts, datos_remotos, metrics, modelo
from src.i18n import pais_label, t


def _firmado(v: float, dec: int, lg: str) -> str:
    """Con signo explícito y la coma o el punto que toque según el idioma.

    El signo importa más que el tamaño en una tabla de coeficientes, y un
    «+» tipeado a mano con el número formateado al estilo del idioma es la
    forma de que «+0.8139» conviva con «< 0,0001» en la misma fila. Pasó.
    """
    return ("+" if v >= 0 else "") + metrics._miles(v, dec, lg)


def _kpi(valor: str, etiqueta: str, contra: str = "", clase: str = "") -> ui.Tag:
    """Un número con su comparación tonta al lado, nunca solo."""
    return ui.div(
        ui.div(valor, class_=f"mod-kpi-num {clase}"),
        ui.div(etiqueta, class_="mod-kpi-et"),
        (ui.div(contra, class_="mod-kpi-contra") if contra else None),
        class_="mod-kpi",
    )


@module.ui
def modelo_ui():
    return ui.div(ui.output_ui("panel"), id="modelo-raiz", class_="modelo")


@module.server
def modelo_server(input, output, session, datos, mercado, lang, tk, activa):

    @reactive.calc
    def m() -> dict:
        # El que se entrenó con el dato que está en pantalla, no el del deploy.
        return modelo.cargar(datos_remotos.rutas(datos()[4])["modelo.json"])

    @reactive.calc
    def prediccion() -> pd.DataFrame:
        """Los títulos de esta semana, con su probabilidad de seguir."""
        ranking = datos()[0]
        mod = m()
        if ranking.empty or not mod:
            return pd.DataFrame()
        ult = modelo.preparar_ultima(ranking)
        if ult.empty:
            return pd.DataFrame()
        return ult.assign(p=modelo.predecir(mod, ult))

    @reactive.calc
    def del_mercado() -> pd.DataFrame:
        pred = prediccion()
        if pred.empty:
            return pred
        propio = pred[pred["pais"].astype(str) == mercado()]
        return propio.sort_values(["categoria", "puesto"])

    @render_plotly
    def g_calibracion():
        mod = m()
        return charts.calibracion(
            (mod.get("prueba") or {}).get("calibracion") or [], tk(), lang()
        )

    @render_plotly
    def g_aciertos():
        return charts.aciertos_por_semana(m().get("historial") or [], tk(), lang())

    @render.ui
    def panel():
        lg = lang()
        mod = m()
        if not mod:
            return ui.div(ui.p(t("mod_sin_modelo", lg)), class_="mod-vacio")

        pr = mod.get("prueba") or {}
        en = mod.get("entrenamiento") or {}
        pred = del_mercado()
        pais = pais_label(mercado(), lg)

        filas = []
        for _, f in pred.iterrows():
            p = float(f["p"])
            filas.append(
                ui.tags.tr(
                    ui.tags.td(f"{int(f['puesto'])}", class_="mod-td-puesto"),
                    ui.tags.td(str(f["titulo"])),
                    ui.tags.td(
                        t("cat_films_corto" if str(f["categoria"]) == "Films"
                          else "cat_tv_corto", lg),
                        class_="mod-td-cat",
                    ),
                    ui.tags.td(
                        ui.div(
                            ui.div(
                                class_="mod-barra-relleno",
                                style=f"width:{p * 100:.1f}%",
                            ),
                            class_="mod-barra",
                        ),
                        class_="mod-td-barra",
                    ),
                    ui.tags.td(metrics.fmt_pct(p * 100, 0, lg),
                               class_="mod-td-p"),
                    class_="mod-fila-alta" if p >= 0.8 else (
                        "mod-fila-baja" if p < 0.4 else ""
                    ),
                )
            )

        coefs = []
        for c in mod.get("coeficientes") or []:
            pv = float(c["p"])
            coefs.append(
                ui.tags.tr(
                    ui.tags.td(t(f"var_{c['variable']}", lg)
                               if c["variable"] != "(constante)"
                               else t("var_constante", lg)),
                    ui.tags.td(_firmado(float(c["coef"]), 4, lg),
                               class_="mod-num"),
                    ui.tags.td(metrics._miles(float(c["error"]), 4, lg),
                               class_="mod-num"),
                    ui.tags.td(_firmado(float(c["wald_z"]), 1, lg),
                               class_="mod-num"),
                    ui.tags.td(
                        "< " + metrics._miles(0.0001, 4, lg) if pv < 1e-4
                        else metrics._miles(pv, 4, lg),
                        class_="mod-num",
                    ),
                    ui.tags.td("✓" if c["significativo"] else "—",
                               class_="mod-sig"),
                )
            )

        return ui.TagList(
            ui.div(
                ui.div(t("mod_rotulo", lg), class_="mod-rotulo"),
                ui.h1(t("mod_titulo", lg), class_="mod-titulo"),
                ui.p(ui.HTML(t("mod_bajada", lg)), class_="mod-bajada"),
                class_="mod-hero",
            ),

            # --- 1. Lo único vivo: la semana en curso -------------------
            ui.div(
                ui.h2(t("mod_ahora_tit", lg, pais=pais), class_="mod-h2"),
                ui.p(ui.HTML(t("mod_ahora", lg)), class_="mod-parrafo"),
                (
                    ui.tags.table(
                        ui.tags.thead(ui.tags.tr(
                            ui.tags.th("#"),
                            ui.tags.th(t("col_titulo", lg)),
                            ui.tags.th(""),
                            ui.tags.th(t("mod_col_prob", lg), colspan="2"),
                        )),
                        ui.tags.tbody(*filas),
                        class_="mod-tabla",
                    ) if filas else ui.p(t("sin_datos", lg), class_="mod-parrafo")
                ),
                class_="mod-bloque",
            ),

            # --- 2. Cuánto acierta, con su comparación ------------------
            ui.div(
                ui.h2(t("mod_cuanto_tit", lg), class_="mod-h2"),
                ui.p(ui.HTML(t("mod_cuanto", lg,
                               semanas=metrics.fmt_entero(pr.get("semanas"), lg),
                               casos=metrics.fmt_entero(pr.get("casos"), lg),
                               desde=pr.get("desde", "—"))),
                     class_="mod-parrafo"),
                ui.div(
                    _kpi(metrics.fmt_pct((pr.get("accuracy") or 0) * 100, 1, lg),
                         t("mod_accuracy", lg),
                         t("mod_contra_tonto", lg, v=metrics.fmt_pct(
                             (pr.get("accuracy_tonta") or 0) * 100, 1, lg))),
                    _kpi(metrics._miles(pr.get("auc"), 4, lg), "AUC",
                         t("mod_contra_azar", lg)),
                    _kpi(metrics._miles(pr.get("brier"), 4, lg), "Brier",
                         t("mod_contra_tonto", lg, v=metrics._miles(
                             pr.get("brier_tonto"), 4, lg))),
                    _kpi(metrics._miles(pr.get("mcfadden_r2"), 4, lg),
                         t("mod_pseudo", lg), t("mod_pseudo_nota", lg)),
                    class_="mod-kpis",
                ),
                ui.p(ui.HTML(t("mod_no_r2", lg)), class_="mod-aviso"),
                ui.div(
                    _kpi(metrics._miles(pr.get("precision"), 3, lg),
                         t("mod_precision", lg)),
                    _kpi(metrics._miles(pr.get("recall"), 3, lg),
                         t("mod_recall", lg)),
                    _kpi(metrics._miles(pr.get("f1"), 3, lg), "F1"),
                    _kpi(metrics._miles(en.get("auc"), 4, lg),
                         t("mod_auc_entrena", lg), t("mod_sobreajuste", lg)),
                    class_="mod-kpis mod-kpis-chicos",
                ),
                class_="mod-bloque",
            ),

            # --- 3. La calibración, que es lo que casi nadie muestra ----
            ui.div(
                ui.h2(t("mod_cal_tit", lg), class_="mod-h2"),
                ui.p(ui.HTML(t("mod_cal", lg)), class_="mod-parrafo"),
                output_widget("g_calibracion", height="380px"),
                ui.p(ui.HTML(t("mod_cal_honesto", lg)), class_="mod-aviso"),
                class_="mod-bloque",
            ),

            # --- 4. Semana por semana ----------------------------------
            ui.div(
                ui.h2(t("mod_sem_tit", lg), class_="mod-h2"),
                ui.p(ui.HTML(t("mod_sem", lg)), class_="mod-parrafo"),
                output_widget("g_aciertos", height="340px"),
                class_="mod-bloque",
            ),

            # --- 5. El modelo por dentro -------------------------------
            ui.div(
                ui.h2(t("mod_coef_tit", lg), class_="mod-h2"),
                ui.p(ui.HTML(t("mod_coef", lg)), class_="mod-parrafo"),
                ui.tags.table(
                    ui.tags.thead(ui.tags.tr(
                        ui.tags.th(t("mod_col_var", lg)),
                        ui.tags.th(t("mod_col_coef", lg), class_="mod-num"),
                        ui.tags.th(t("mod_col_error", lg), class_="mod-num"),
                        ui.tags.th("Wald z", class_="mod-num"),
                        ui.tags.th("p", class_="mod-num"),
                        ui.tags.th("p < " + metrics._miles(0.05, 2, lg),
                                   class_="mod-sig"),
                    )),
                    ui.tags.tbody(*coefs),
                    class_="mod-tabla mod-tabla-coef",
                ),
                ui.p(ui.HTML(t("mod_coef_lectura", lg)), class_="mod-parrafo"),
                ui.p(ui.HTML(t("mod_metodo", lg)), class_="mod-aviso"),
                class_="mod-bloque mod-final",
            ),
        )
