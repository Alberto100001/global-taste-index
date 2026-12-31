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
from shinywidgets import output_widget, render_plotly

from src import charts, config, metrics, narrative
from src.i18n import pais_label, t

# El umbral que separa "gusto propio alto" de "bajo" en el texto de la
# portada. No es un número de industria: es la mediana observada, y por eso
# la portada no lo dice como si fuera una ley, sino que muestra los dos
# extremos y deja que el lector vea la distancia.
_POSTER = "https://image.tmdb.org/t/p/w342"


def _num(valor, lang: str, dec: int = 3) -> str:
    return metrics._miles(valor, dec, lang) if valor is not None else "—"



def _marca(valor: float, etiqueta: str, cifra: str, clase: str = "") -> ui.Tag:
    """Una marca sobre la escala 0–1, posicionada por su propio valor."""
    return ui.div(
        ui.div(class_="esc-aguja"),
        ui.div(
            ui.div(cifra, class_="esc-cifra"),
            ui.div(etiqueta, class_="esc-et"),
            class_="esc-texto",
        ),
        class_=f"esc-marca {clase}",
        style=f"left: {max(0.0, min(1.0, valor)) * 100:.2f}%",
    )


def _tira_caratulas(items: list) -> ui.Tag:
    """Las carátulas de la semana. Evidencia, no decoración."""
    if not items:
        return ui.div()
    return ui.div(
        ui.div(
            *[
                ui.img(
                    src=f"{_POSTER}{it['poster']}",
                    alt=it["titulo"],
                    title=it["titulo"],
                    loading="lazy",
                    class_="tapa",
                )
                for it in items
            ],
            class_="tira-pista",
        ),
        class_="tira revelar",
    )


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
    idioma,
    tk,
    sello,
):
    """`destino` es un `reactive.value` que el padre vigila para cambiar de vista.

    No se le pasa una función que haga el cambio: `ui.update_navs` toma el
    namespace de la sesión desde la que se llama, así que invocada acá adentro
    buscaría un navset "inicio-vista" que no existe. El botón se veía bien y
    no hacía nada — la peor forma de romperse, porque no da error.

    El módulo sólo **anuncia** a dónde quiere ir. Quién mueve la vista, y en
    qué sesión, lo decide el padre.
    """

    # El selector de idioma de la barra lateral no se ve en la portada: la
    # barra arranca plegada y acá no hay filtros. Quien entra en inglés no
    # tiene cómo cambiarlo sin desplegar un panel que no sabe que existe.
    # Mismo patrón que las puertas: el módulo anuncia, el padre actúa, porque
    # `update_select` acá adentro buscaría un "inicio-lang" que no existe.
    @reactive.effect
    @reactive.event(input.idioma_es)
    def _a_espaniol():
        idioma.set(("es", input.idioma_es()))

    @reactive.effect
    @reactive.event(input.idioma_en)
    def _a_ingles():
        idioma.set(("en", input.idioma_en()))

    @reactive.effect
    @reactive.event(input.ir_tablero)
    def _al_tablero():
        destino.set(("tablero", input.ir_tablero()))

    @reactive.effect
    @reactive.event(input.ir_presentacion)
    def _a_laminas():
        destino.set(("presentacion", input.ir_presentacion()))

    @reactive.effect
    @reactive.event(input.ir_modelo_p)
    def _al_modelo():
        destino.set(("modelo", input.ir_modelo_p()))

    @reactive.effect
    @reactive.event(input.ir_trivia_p)
    def _a_la_trivia():
        destino.set(("trivia", input.ir_trivia_p()))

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
    def escala() -> dict:
        """Dónde cae cada cosa en la escala del índice.

        Los dos extremos solos no ubican a nadie: 0,866 y 0,396 son dos
        números sueltos hasta que se ve el promedio en el medio y el mercado
        propio al lado. Alberto pidió exactamente esto — "no me dice cuánto
        es el promedio".
        """
        b = base()
        if b.empty:
            return {}
        g = metrics.ranking_paises_por_gusto(b)
        if g.empty:
            return {}
        lat = g[g["pais"].isin(config.LATAM)]
        g2 = g.sort_values("indice_local", ascending=False).reset_index(drop=True)
        fila_ar = g2.index[g2["pais"] == "Argentina"]
        return {
            "promedio": float(g["indice_local"].mean()),
            "mediana": float(g["indice_local"].median()),
            "latam": float(lat["indice_local"].mean()) if not lat.empty else None,
            "latam_min": float(lat["indice_local"].min()) if not lat.empty else None,
            "latam_max": float(lat["indice_local"].max()) if not lat.empty else None,
            "latam_n": int(len(lat)),
            "ar": float(g2.loc[fila_ar[0], "indice_local"]) if len(fila_ar) else None,
            "ar_puesto": int(fila_ar[0]) + 1 if len(fila_ar) else None,
            "total": int(len(g2)),
        }

    @reactive.calc
    def mapa_df() -> pd.DataFrame:
        b = base()
        if b.empty:
            return pd.DataFrame()
        g = metrics.ranking_paises_por_gusto(b)
        if g.empty:
            return pd.DataFrame()
        g = g.copy()
        g["pais"] = g["pais"].astype(str)
        return g

    @reactive.calc
    def caratulas() -> list:
        """Las carátulas de los títulos más vistos de la semana.

        Son evidencia, no decoración: salen de los mismos títulos que el
        índice está midiendo, así que cambian cuando cambia el dato. El
        cruce va por `titulo` porque `titulos.parquet` no tiene la columna
        `clave` del ranking — mismo camino que usa la presentación.
        """
        b = base()
        titulos = datos()[2]
        if b.empty or titulos is None or titulos.empty:
            return []
        tapas = metrics.tapas_por_titulo(titulos, lang())
        if not tapas:
            return []
        ultima = b["semana"].max()
        sem = b[b["semana"] == ultima]
        top = (
            sem.groupby("titulo", observed=True)
            .agg(paises=("pais", "nunique"))
            .reset_index()
            .sort_values("paises", ascending=False)
        )
        salida = []
        for _, fila in top.iterrows():
            nombre = str(fila["titulo"])
            if nombre in tapas:
                salida.append({"titulo": nombre, "poster": tapas[nombre]})
            if len(salida) == 12:
                break
        return salida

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
    @render_plotly
    def mapa():
        return charts.mapa_de_gusto(
            mapa_df(), tk(), lang(),
            paises_total=base()["pais"].astype(str).unique().tolist()
            if not base().empty else None,
        )

    @render.ui
    def portada():
        lg = lang()
        alto, bajo, cuantos = extremos()
        h = hechos()
        tam = tamanio()

        if not tam:
            return ui.div(ui.p(t("inicio_sin_datos", lg)), class_="inicio-vacio")

        lider = (h.get("lider") or {}) if h else {}
        esc = escala()
        pais_alto = pais_label(str(alto.get("pais", "")), lg) if alto else "—"
        pais_bajo = pais_label(str(bajo.get("pais", "")), lg) if bajo else "—"

        return ui.TagList(
            # --- 0. El idioma -------------------------------------------
            ui.div(
                # El membrete no se ve en la portada porque la banda está
                # oculta acá. Un portafolio sin firma no es discreto, es
                # anónimo — y la chapa avisa que es una muestra.
                sello(lg),
                ui.div(
                ui.input_action_button(
                    "idioma_es", "ES",
                    class_="inicio-idioma" + (" es-actual" if lg == "es" else ""),
                ),
                ui.input_action_button(
                    "idioma_en", "EN",
                    class_="inicio-idioma" + (" es-actual" if lg == "en" else ""),
                ),
                class_="inicio-idiomas",
                ),
                class_="inicio-barra-sup",
            ),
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
            _tira_caratulas(caratulas()),

            # --- 2. Qué es el índice, con los dos extremos reales --------
            ui.div(
                ui.h2(t("inicio_que_es_tit", lg), class_="inicio-h2"),
                ui.p(ui.HTML(t("inicio_que_es", lg)), class_="inicio-parrafo"),
                # La escala. Antes eran dos números sueltos, 0,866 y 0,396,
                # sin nada que los ubicara: no se veía que fueran los bordes
                # de algo. Ahora se ven sobre la recta de 0 a 1, con el
                # promedio en el medio y LATAM al lado — que es lo que
                # Alberto pidió saber y no estaba.
                ui.div(
                    ui.div(
                        ui.div(t("esc_cero", lg), class_="esc-tope esc-izq"),
                        ui.div(t("esc_uno", lg), class_="esc-tope esc-der"),
                        class_="esc-topes",
                    ),
                    ui.div(
                        ui.div(class_="esc-via"),
                        (
                            ui.div(
                                class_="esc-tramo",
                                style=(
                                    f"left: {bajo.get('indice_local', 0) * 100:.2f}%;"
                                    f"width: {(alto.get('indice_local', 0) - bajo.get('indice_local', 0)) * 100:.2f}%"
                                ),
                            ) if alto and bajo else None
                        ),
                        (
                            ui.div(
                                class_="esc-latam",
                                style=(
                                    f"left: {esc['latam_min'] * 100:.2f}%;"
                                    f"width: {(esc['latam_max'] - esc['latam_min']) * 100:.2f}%"
                                ),
                            ) if esc.get("latam_min") is not None else None
                        ),
                        _marca(bajo.get("indice_local", 0), pais_bajo,
                               _num(bajo.get("indice_local"), lg), "esc-bajo"),
                        (
                            _marca(esc["latam"], t("esc_latam", lg),
                                   _num(esc["latam"], lg), "esc-mid")
                            if esc.get("latam") is not None else None
                        ),
                        (
                            _marca(esc["promedio"], t("esc_promedio", lg),
                                   _num(esc["promedio"], lg), "esc-prom")
                            if esc.get("promedio") is not None else None
                        ),
                        _marca(alto.get("indice_local", 0), pais_alto,
                               _num(alto.get("indice_local"), lg), "esc-alto"),
                        class_="esc-pista",
                    ),
                    class_="escala",
                ),
                ui.p(
                    ui.HTML(t(
                        # "Todos por debajo" se comprueba, no se supone: con
                        # 18 países, Bolivia queda a menos de una centésima.
                        "esc_lectura"
                        if (esc.get("latam_max") or 0) < (esc.get("promedio") or 0)
                        else "esc_lectura_repartida", lg,
                        n=metrics.fmt_entero(esc.get("latam_n", 0), lg),
                        latam=_num(esc.get("latam"), lg),
                        prom=_num(esc.get("promedio"), lg),
                        puesto=metrics.fmt_entero(esc.get("ar_puesto"), lg),
                        total=metrics.fmt_entero(esc.get("total"), lg),
                    )) if esc.get("latam") is not None else "",
                    class_="inicio-parrafo esc-lectura",
                ),
                ui.p(
                    t("inicio_extremos_pie", lg,
                      paises=metrics.fmt_entero(cuantos, lg)),
                    class_="inicio-nota",
                ),
                class_="inicio-bloque revelar",
            ),

            # --- 2b. El mapa -------------------------------------------
            ui.div(
                ui.h2(t("inicio_mapa_tit", lg), class_="inicio-h2"),
                ui.p(ui.HTML(t("inicio_mapa", lg)), class_="inicio-parrafo"),
                ui.div(output_widget("mapa", height="100%"),
                       class_="inicio-mapa-caja"),
                ui.p(t("inicio_mapa_pie", lg), class_="inicio-nota"),
                class_="inicio-bloque revelar",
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
                class_="inicio-bloque revelar",
            ),

            # --- 4. Las cuatro puertas ----------------------------------
            # El modelo y la trivia existían sólo como botones de la banda,
            # que no se ve hasta haber entrado a algún lado. Quien llegaba a
            # la portada y se iba no se enteraba nunca de que estaban.
            ui.div(
                ui.h2(t("inicio_entrar_tit", lg), class_="inicio-h2"),
                ui.div(
                    _puerta("ir_presentacion", t("inicio_puerta_pres", lg),
                            t("inicio_puerta_pres_sub", lg), "primaria",
                            _MARCAS["presentacion"]),
                    _puerta("ir_tablero", t("inicio_puerta_tab", lg),
                            t("inicio_puerta_tab_sub", lg), "secundaria",
                            _MARCAS["tablero"]),
                    _puerta("ir_modelo_p", t("inicio_puerta_mod", lg),
                            t("inicio_puerta_mod_sub", lg), "secundaria",
                            _MARCAS["modelo"]),
                    _puerta("ir_trivia_p", t("inicio_puerta_triv", lg),
                            t("inicio_puerta_triv_sub", lg), "secundaria",
                            _MARCAS["trivia"]),
                    class_="inicio-puertas",
                ),
                class_="inicio-bloque inicio-final revelar",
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


def _puerta(id_: str, titulo: str, sub: str, clase: str, marca: str = ""):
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
            ui.div(ui.HTML(marca), class_="inicio-puerta-marca") if marca else None,
            ui.div(titulo, class_="inicio-puerta-tit"),
            ui.div(sub, class_="inicio-puerta-sub"),
        ),
        class_=f"inicio-puerta inicio-puerta-{clase}",
    )


# Dibujadas acá y no traídas de afuera: son cuatro trazos, y un `<img>` a un
# servidor ajeno sería una petición más que puede tardar o no llegar, en la
# primera pantalla que ve alguien. `currentColor` las hace seguir el color de
# la puerta, así la primaria las dibuja en blanco sin una regla aparte.
_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">')

_MARCAS = {
    # Una lámina con su triángulo de reproducción.
    "presentacion": _SVG + '<rect x="2.5" y="4" width="19" height="13" rx="1.6"/>'
                           '<path d="M10 8.2l4.4 2.3L10 12.8z" fill="currentColor"/>'
                           '<path d="M8 20.5h8"/></svg>',
    # Tres barras: el tablero.
    "tablero": _SVG + '<path d="M3 20.5h18"/><rect x="4.5" y="11" width="3.6" height="7"/>'
                      '<rect x="10.2" y="6" width="3.6" height="12"/>'
                      '<rect x="15.9" y="13.5" width="3.6" height="4.5"/></svg>',
    # Una curva que sigue y el punto que todavía no pasó.
    "modelo": _SVG + '<path d="M3 17.5c3.5 0 5-7.5 8.5-7.5 2.6 0 3.4 3.4 5.4 3.4"/>'
                     '<path d="M16.9 13.4L21 7.5" stroke-dasharray="2.4 2.2"/>'
                     '<circle cx="21" cy="7.5" r="1.9" fill="currentColor" stroke="none"/>'
                     '<path d="M3 3.5v17h18"/></svg>',
    # El signo de pregunta de la trivia.
    "trivia": _SVG + '<circle cx="12" cy="12" r="9"/>'
                     '<path d="M9.4 9.4a2.7 2.7 0 1 1 3.5 2.6c-.6.2-.9.7-.9 1.3v.6"/>'
                     '<circle cx="12" cy="17.1" r="1" fill="currentColor" stroke="none"/>'
                     '</svg>',
}
