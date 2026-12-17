"""La portada: lo primero que ve alguien que no sabe qué es esto.

**Por qué existe.** Hasta ahora el que entraba caía directo en el tablero: una
grilla densa de gráficos, filtros y un número llamado "gusto propio promedio"
que no dice nada por sí solo. Un reclutador que abre el link tiene que deducir
qué está mirando antes de poder juzgarlo, y la mayoría no se toma ese trabajo.

**Qué NO es.** No es un folleto. Cada sección muestra el dato de verdad, el
mismo que calcula el tablero: el título de la semana, los dos países de los
extremos con sus índices, el tamaño real de la serie. Si el ETL trae otra
semana, la portada cambia sola. Una portada con números inventados o
congelados sería peor que no tenerla, porque la primera impresión seria que
el dato es decorativo.

**Cómo se lee.** Cuatro bloques en orden de "qué es" a "mostrame": el titular
con la prueba de que está vivo, el índice explicado con sus dos extremos
reales, de dónde sale el dato y qué NO mide, y las dos puertas.
"""

from __future__ import annotations

import pandas as pd
from shiny import module, reactive, render, ui

from src import metrics, narrative
from src.i18n import pais_label, t

# El umbral que separa "gusto propio alto" de "bajo" en el texto de la
# portada. No es un número de industria: es la mediana observada, y por eso
# la portada no lo dice como si fuera una ley, sino que muestra los dos
# extremos y deja que el lector vea la distancia.
_EXTREMOS = 1


def _num(valor, lang: str, dec: int = 3) -> str:
    return metrics._miles(valor, dec, lang) if valor is not None else "—"


@module.ui
def inicio_ui():
    return ui.div(
        ui.output_ui("portada"),
        id="inicio-raiz",
        class_="inicio",
    )


@module.server
def inicio_server(
    input, output, session,
    datos,
    ranking_sin_filtro,
    semanas_filtro,
    lang,
    activa,
    destino,
):
    """`destino` es un `reactive.value` que el padre vigila para cambiar de vista.

    No se le pasa una función que haga el cambio: `ui.update_navs` toma el
    namespace de la sesión desde la que se llama, así que invocada acá adentro
    buscaría un navset "inicio-vista" que no existe. El botón se veía bien y
    no hacía nada — la peor forma de romperse, porque no da error.

    El módulo sólo **anuncia** a dónde quiere ir. Quién mueve la vista, y en
    qué sesión, lo decide el padre.
    """

    @reactive.effect
    @reactive.event(input.ir_tablero)
    def _al_tablero():
        destino.set(("tablero", input.ir_tablero()))

    @reactive.effect
    @reactive.event(input.ir_presentacion)
    def _a_laminas():
        destino.set(("presentacion", input.ir_presentacion()))

    @reactive.calc
    def base() -> pd.DataFrame:
        return ranking_sin_filtro()

    @reactive.calc
    def extremos() -> tuple[dict, dict, int]:
        """Los dos países de las puntas del índice, y cuántos entraron.

        Se calcula sobre el mismo ranking que el tablero, sin filtro de país:
        el índice se mide contra el mundo, no contra una selección. Si la
        portada usara otro denominador daría otro número con el mismo nombre.
        """
        b = base()
        if b.empty:
            return {}, {}, 0
        gusto = metrics.ranking_paises_por_gusto(b)
        if gusto.empty:
            return {}, {}, 0
        return (
            gusto.iloc[0].to_dict(),
            gusto.iloc[-1].to_dict(),
            len(gusto),
        )

    @reactive.calc
    def hechos() -> dict:
        b = base()
        if b.empty:
            return {}
        return narrative.hallazgos(b, datos()[1], datos()[2], lang()) or {}

    @reactive.calc
    def tamanio() -> dict:
        b = base()
        if b.empty:
            return {}
        return {
            "paises": int(b["pais"].nunique()),
            "semanas": int(b["semana"].nunique()),
            "titulos": int(b["titulo"].nunique()),
        }

    # ------------------------------------------------------------------ #
    @render.ui
    def portada():
        lg = lang()
        alto, bajo, cuantos = extremos()
        h = hechos()
        tam = tamanio()

        if not tam:
            return ui.div(ui.p(t("inicio_sin_datos", lg)), class_="inicio-vacio")

        lider = (h.get("lider") or {}) if h else {}
        pais_alto = pais_label(str(alto.get("pais", "")), lg) if alto else "—"
        pais_bajo = pais_label(str(bajo.get("pais", "")), lg) if bajo else "—"

        return ui.TagList(
            # --- 1. El titular, con la prueba de que esto está vivo ------
            ui.div(
                ui.div(t("inicio_sobretitulo", lg), class_="inicio-sobre"),
                ui.h1(t("app_titulo", lg), class_="inicio-titulo"),
                ui.p(ui.HTML(t("inicio_bajada", lg)), class_="inicio-bajada"),
                (
                    ui.div(
                        ui.HTML(t(
                            "inicio_vivo", lg,
                            titulo=str(lider.get("titulo", "—")),
                            paises=metrics.fmt_entero(lider.get("paises"), lg),
                            total=metrics.fmt_entero(tam["paises"], lg),
                        )),
                        class_="inicio-vivo",
                    )
                    if lider else None
                ),
                class_="inicio-hero",
            ),

            # --- 2. Qué es el índice, con los dos extremos reales --------
            ui.div(
                ui.h2(t("inicio_que_es_tit", lg), class_="inicio-h2"),
                ui.p(ui.HTML(t("inicio_que_es", lg)), class_="inicio-parrafo"),
                ui.div(
                    _extremo(
                        t("inicio_extremo_alto", lg), pais_alto,
                        _num(alto.get("indice_local"), lg), t("gloss_alto", lg),
                        "alto",
                    ),
                    ui.div(class_="inicio-regla"),
                    _extremo(
                        t("inicio_extremo_bajo", lg), pais_bajo,
                        _num(bajo.get("indice_local"), lg), t("gloss_bajo", lg),
                        "bajo",
                    ),
                    class_="inicio-extremos",
                ),
                ui.p(
                    t("inicio_extremos_pie", lg,
                      paises=metrics.fmt_entero(cuantos, lg)),
                    class_="inicio-nota",
                ),
                class_="inicio-bloque",
            ),

            # --- 3. De dónde sale, y qué NO mide ------------------------
            ui.div(
                ui.h2(t("inicio_fuente_tit", lg), class_="inicio-h2"),
                ui.div(
                    _cifra(metrics.fmt_entero(tam["paises"], lg),
                           t("kpi_paises", lg)),
                    _cifra(metrics.fmt_entero(tam["semanas"], lg),
                           t("kpi_semanas", lg)),
                    _cifra(metrics.fmt_entero(tam["titulos"], lg),
                           t("kpi_titulos", lg)),
                    class_="inicio-cifras",
                ),
                ui.p(ui.HTML(t("inicio_fuente", lg)), class_="inicio-parrafo"),
                ui.p(ui.HTML(t("inicio_limite", lg)), class_="inicio-limite"),
                class_="inicio-bloque",
            ),

            # --- 4. Las dos puertas -------------------------------------
            ui.div(
                ui.h2(t("inicio_entrar_tit", lg), class_="inicio-h2"),
                ui.div(
                    _puerta("ir_presentacion", t("inicio_puerta_pres", lg),
                            t("inicio_puerta_pres_sub", lg), "primaria"),
                    _puerta("ir_tablero", t("inicio_puerta_tab", lg),
                            t("inicio_puerta_tab_sub", lg), "secundaria"),
                    class_="inicio-puertas",
                ),
                class_="inicio-bloque inicio-final",
            ),
        )


# --------------------------------------------------------------------------- #
# Piezas
# --------------------------------------------------------------------------- #
def _extremo(rotulo: str, pais: str, indice: str, glosa: str, cual: str):
    return ui.div(
        ui.div(rotulo, class_="inicio-ext-rotulo"),
        ui.div(indice, class_=f"inicio-ext-num inicio-ext-{cual}"),
        ui.div(pais, class_="inicio-ext-pais"),
        ui.div(glosa, class_="inicio-ext-glosa"),
        class_="inicio-extremo",
    )


def _cifra(valor: str, etiqueta: str):
    return ui.div(
        ui.div(valor, class_="inicio-cifra-num"),
        ui.div(etiqueta, class_="inicio-cifra-et"),
        class_="inicio-cifra",
    )


def _puerta(id_: str, titulo: str, sub: str, clase: str):
    """Una puerta de entrada.

    `input_action_button` y no `ui.tags.button`: dentro de un `@module.ui`
    sólo los constructores de Shiny resuelven el id contra el namespace del
    módulo. Con el tag crudo el botón salía como "ir_tablero" en vez de
    "inicio-ir_tablero" y el servidor no lo escuchaba nunca — se veía bien y
    no hacía nada, que es la peor forma de romperse.
    """
    return ui.input_action_button(
        id_,
        ui.TagList(
            ui.div(titulo, class_="inicio-puerta-tit"),
            ui.div(sub, class_="inicio-puerta-sub"),
        ),
        class_=f"inicio-puerta inicio-puerta-{clase}",
    )
