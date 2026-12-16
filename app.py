"""Índice de Gusto Global — qué mira cada país en Netflix.

Aplicación Shiny para Python sobre el Top 10 oficial que Netflix publica en
Tudum: 94 países, 285 semanas, una sola fuente y un solo reloj. El cruce con
TMDB agrega género, año y país de origen.

Este archivo es sólo composición: los filtros, el flujo reactivo y el armado de
la página. El cálculo vive en `src/metrics.py`, el texto en `src/narrative.py`,
las figuras en `src/charts.py` y la ingesta en `src/etl/`.

Para correrla:
    shiny run app.py --reload
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import logging

import pandas as pd
from faicons import icon_svg
from shiny import App, reactive, render, ui
from shiny.types import SilentException
from shinywidgets import output_widget, render_plotly

from src import charts, config, metrics, narrative
from src.etl import pipeline
from src.i18n import IDIOMAS, categoria_label, genero_label, t
from src.modules.data_quality import _fecha_http, calidad_server, calidad_ui
from src.modules.kpis import kpis_server, kpis_ui
from src.modules.narrative_panel import narrativa_server, narrativa_ui
from src.theme import MARCA_NAVY, tema

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
log = logging.getLogger("app")

# Selecciones rápidas de países. No son regiones geográficas sino grupos de
# lectura: lo que alguien querría comparar de un saque.
GRUPOS_PAISES = {
    "hispano": ["Argentina", "Spain", "Mexico", "Chile", "Colombia", "Peru"],
    "g7": ["United States", "United Kingdom", "France", "Germany", "Italy",
           "Japan", "Canada"],
    "asia": ["Japan", "South Korea", "Taiwan", "Thailand", "India",
             "Indonesia", "Philippines"],
    "latam": ["Argentina", "Brazil", "Mexico", "Chile", "Colombia", "Peru",
              "Uruguay"],
}


# --------------------------------------------------------------------------- #
# Tema
# --------------------------------------------------------------------------- #
_REGLAS_CSS = """
        /* --- Encabezado ------------------------------------------------ */
        .marca { display: flex; align-items: center; gap: .7rem; }
        .marca-logo { width: 34px; height: 34px; flex: 0 0 34px; }
        .app-titulo { font-weight: 650; letter-spacing: -.015em;
                      font-size: 1.05rem; line-height: 1.2; }
        .app-sub { font-size: .78rem; opacity: .65; font-weight: 400; }
        .cab-meta { display: flex; align-items: center; gap: 1.1rem;
                    margin-left: auto; font-size: .74rem; }
        /* Las dos mitades del encabezado son salidas del servidor, asi que
           cada una viaja dentro de su propio div. Sin esto los dos envoltorios
           se reparten el ancho por igual y la ficha tecnica deja de ir pegada
           a la derecha. */
        #cab_marca { flex: 0 0 auto; }
        #cab_meta { flex: 1 1 auto; min-width: 0; }
        .cab-dato { line-height: 1.25; white-space: nowrap; }
        .cab-dato b { display: block; font-size: .92rem; font-weight: 600; }
        .cab-dato span { opacity: .6; }
        @media (max-width: 991px) { .cab-meta { display: none; } }

        /* --- KPIs -------------------------------------------------------- */
        .kpi-card .value-box-area { padding: .55rem .8rem; }
        .kpi-card .value-box-showcase { padding: .45rem .55rem 0 0; }
        /* bslib impone `min-width: 50px` a los iconos del showcase. Con un alto
           de 1.15rem (18 px) eso los estiraba a una relacion de 2.7 y se veian
           deformados. Se neutraliza con mas especificidad que su regla y se
           deja que el estilo inline de icon_svg mande: ese sale del viewBox,
           que no es cuadrado en varios iconos. */
        .bslib-value-box.kpi-card .value-box-showcase svg {
          min-width: 0; max-width: none;
        }
        .kpi-valor { font-size: 1.35rem; font-weight: 650; line-height: 1.15; }
        /* El texto de variacion se parte en dos lineas en vez de recortarse:
           "sin periodo previo comparable" no entra en 190 px. */
        .kpi-delta { font-size: .72rem; margin-top: .25rem; line-height: 1.3;
                     white-space: normal; overflow-wrap: anywhere; }
        .kpi-card .value-box-area > div { overflow: visible; }
        .bslib-value-box .value-box-title { font-size: .78rem; }
        .bslib-value-box .value-box-showcase { opacity: .45; }

        /* --- Narrativa y gráficos --------------------------------------- */
        .narrativa-texto { padding: .4rem 1rem .2rem; font-size: .95rem;
                           line-height: 1.6; }
        .narrativa-texto p { margin-bottom: .7rem; }
        .narrativa-card .card-header { font-weight: 600; }
        .grafico-sub { font-size: .78rem; opacity: .65; font-weight: 400;
                       display: block; margin-top: .1rem; }

        /* --- Medidores ---------------------------------------------------- */
        .medidores-card { margin-bottom: .7rem; }
        /* En pantalla tactil Plotly deja la barra de herramientas siempre
           visible, y en una aguja de 170 px tapa el titulo. No hay nada que
           hacer con zoom ni lazo sobre un medidor: se oculta. */
        .medidores-card .modebar { display: none !important; }
        .medidores-card .card-header { font-weight: 600; font-size: .82rem; }
        .medidores-pie { padding: 0 1rem .6rem; font-size: .66rem; opacity: .55;
                         line-height: 1.5; }

        /* --- Vinetas del resumen ejecutivo ------------------------------- */
        .vineta-bloque { padding: .2rem 0; }
        .vineta-titulo { display: flex; align-items: center; gap: .4rem;
                         font-size: .78rem; font-weight: 700;
                         text-transform: uppercase; letter-spacing: .06em;
                         margin-bottom: .35rem; }
        .vineta-mejor { color: var(--gti-bueno, #006300); }
        .vineta-alerta { color: var(--gti-malo, #b3332f); }
        .vineta-icono { display: inline-flex; opacity: .85; }
        /* Vineta nativa en vez de un ::before con content escapado: libsass
           convierte el escape en un caracter no ASCII, mete un BOM al inicio
           del CSS compilado, y Shiny lo escribe con la codificacion local de
           Windows, que no puede representarlo. La app no arranca. */
        .vineta-lista { list-style: disc outside; padding-left: 1.05rem;
                        margin: 0; }
        .vineta-lista li { margin-bottom: .55rem; font-size: .88rem;
                           line-height: 1.45; }
        .vineta-lista li::marker { color: var(--bs-secondary-color); }
        .vineta-lista li p { display: inline; margin: 0; }
        /* El puntero de pestana se lee como etiqueta de navegacion, no como
           parte de la frase: por eso va en chip y no entre parentesis. */
        .vineta-pestana { display: inline-block; margin-left: .4rem;
                          padding: .02rem .4rem; border-radius: 999px;
                          border: 1px solid var(--bs-border-color);
                          font-size: .66rem; font-weight: 600;
                          text-transform: uppercase; letter-spacing: .04em;
                          opacity: .7; white-space: nowrap;
                          vertical-align: 1px; }

        /* --- Barra de fuentes ------------------------------------------- */
        .fuentes-barra { display: flex; align-items: center; gap: .45rem;
                         flex-wrap: wrap; margin: 0 0 .7rem; font-size: .7rem; }
        .fuentes-etiqueta { opacity: .55; font-weight: 600;
                            text-transform: uppercase; letter-spacing: .05em; }
        .fuente-chip { display: inline-flex; align-items: baseline; gap: .4rem;
                       padding: .14rem .55rem; border-radius: 999px;
                       border: 1px solid var(--bs-border-color);
                       background: var(--bs-body-bg); }
        .fuente-nombre { font-weight: 650; }
        .fuente-fecha { opacity: .75; font-variant-numeric: tabular-nums; }
        .fuente-estado { opacity: .5; font-size: .64rem;
                         text-transform: uppercase; letter-spacing: .04em; }
        /* Una fuente que dejo de publicar no se disimula: se marca. */
        .fuente-chip-vieja { border-color: #d39b00;
                             background: rgba(250, 178, 25, 0.10); }
        .fuente-chip-vieja .fuente-estado { color: #9a6b00; opacity: .9; }

        /* --- Titulo de cada acto ------------------------------------------ */
        .acto { line-height: 1.2; text-align: left; }
        .acto-titulo { font-weight: 650; font-size: .92rem; }
        .acto-sub { font-size: .68rem; opacity: .6; font-weight: 400; }
        @media (max-width: 767px) { .acto-sub { display: none; } }

        .aviso-vacio { display: flex; align-items: flex-start;
                       padding: .7rem .9rem; margin-bottom: .8rem;
                       border: 1px solid #d39b00; border-radius: .5rem;
                       background: rgba(250, 178, 25, 0.10);
                       font-size: .82rem; line-height: 1.45; }

        .tabla-calidad { font-size: .8rem; margin-bottom: 0; }
        .tabla-calidad th { font-weight: 600; opacity: .7; }

        /* --- Sello de borrador ------------------------------------------- */
        .sello-draft {
          display: inline-flex; align-items: center; gap: .35rem;
          margin-left: .6rem; padding: .12rem .5rem;
          border: 1px solid currentColor; border-radius: 999px;
          font-size: .62rem; font-weight: 700; letter-spacing: .09em;
          text-transform: uppercase; white-space: nowrap;
          color: #9a6b00; background: rgba(250, 178, 25, 0.12);
          vertical-align: middle;
        }
        :root[data-bs-theme="dark"] .sello-draft {
          color: #fab219; background: rgba(250, 178, 25, 0.14);
        }
        .sello-autor { font-weight: 500; letter-spacing: .02em;
                       text-transform: none; opacity: .85; }
        @media (max-width: 575px) { .sello-autor { display: none; } }

        /* --- Modo oscuro: el azul de marca no sirve como color de interfaz
           ---------------------------------------------------------------
           El azul marino #1F3864 sobre el fondo #1d1f21 casi no tiene
           contraste, y de ahi salian las pestanias inactivas en un gris
           azulado lavado que cansa la vista. Se reemplaza por un paso claro
           de la misma rampa azul ya validada que usan los graficos. */
        :root[data-bs-theme="dark"] {
          --bs-primary: #6da7ec;
          --bs-primary-rgb: 109, 167, 236;
          --bs-link-color: #86b6ef;
          --bs-link-color-rgb: 134, 182, 239;
          --bs-link-hover-color: #b7d3f6;
          --bs-nav-link-color: #86b6ef;
          --bs-nav-link-hover-color: #cde2fb;
          --bs-nav-tabs-link-active-color: #f0efec;
          --gti-bueno: #0ca30c;
          --gti-malo: #ef7a76;
          accent-color: #6da7ec;
        }
        :root[data-bs-theme="dark"] .nav-link:not(.active) { color: #94a9c4; }
        :root[data-bs-theme="dark"] .nav-link:not(.active):hover { color: #cde2fb; }
        :root[data-bs-theme="dark"] .form-check-input:checked {
          background-color: #6da7ec; border-color: #6da7ec;
        }
        :root[data-bs-theme="dark"] .btn-outline-primary {
          --bs-btn-color: #86b6ef; --bs-btn-border-color: #4f7fb8;
          --bs-btn-hover-bg: #2a78d6; --bs-btn-hover-border-color: #2a78d6;
          --bs-btn-hover-color: #ffffff;
        }

        @media (max-width: 575px) { .kpi-valor { font-size: 1.25rem; } }
"""

_DEFAULTS_CSS = {
    "body-bg": "#f9f9f7",
    "body-color": "#0b0b0b",
    "border-radius": "0.55rem",
    "card-border-color": "rgba(11,11,11,0.10)",
    "font-family-sans-serif": "Inter, 'Segoe UI', system-ui, sans-serif",
}


def _nombre_tema() -> str:
    """Nombre del tema con un hash del CSS, para romper la caché del navegador.

    Shiny publica el tema compilado en /lib/shiny-theme-<nombre>-<bootstrap>/,
    una ruta que no cambia cuando cambian los estilos. El navegador sirve
    entonces el CSS viejo desde su caché y un rediseño no se ve hasta un
    refresco forzado, que el visitante no tiene por qué saber que hace falta.
    """
    firma = hashlib.sha256(
        (_REGLAS_CSS + repr(sorted(_DEFAULTS_CSS.items())) + MARCA_NAVY).encode("utf-8")
    ).hexdigest()[:10]
    return f"gti{firma}"


TEMA = (
    ui.Theme(preset="shiny", name=_nombre_tema())
    .add_defaults(primary=MARCA_NAVY, **_DEFAULTS_CSS)
    .add_rules(_REGLAS_CSS)
)

_JS_TEMA = """
Shiny.addCustomMessageHandler('set-theme', function(modo) {
  document.documentElement.setAttribute('data-bs-theme', modo);
});
"""

# Marca propia: un globo cuyos meridianos son barras de un gráfico. SVG
# embebido para no depender de un archivo ni de una CDN.
_LOGO = ui.HTML(
    f"""
<svg class="marca-logo" viewBox="0 0 40 40" role="img" aria-label="Global Taste Index">
  <rect x="1" y="1" width="38" height="38" rx="9" fill="{MARCA_NAVY}"/>
  <circle cx="20" cy="20" r="12.5" fill="none" stroke="#ffffff"
          stroke-opacity=".45" stroke-width="1.5"/>
  <rect x="11.5" y="22.5" width="3.4" height="6" rx="1" fill="#ffffff" fill-opacity=".95"/>
  <rect x="18.3" y="16" width="3.4" height="12.5" rx="1" fill="#ffffff" fill-opacity=".95"/>
  <rect x="25.1" y="19.5" width="3.4" height="9" rx="1" fill="#ffffff" fill-opacity=".95"/>
</svg>
"""
)


def _sello_draft():
    """Chapa de borrador al lado del título. Vacía `GTI_MARCA_AGUA` la saca."""
    if not config.MARCA_AGUA:
        return None
    partes = [p.strip() for p in config.MARCA_AGUA.split("\n") if p.strip()]
    etiqueta = partes[0] if partes else "Draft"
    autor = " ".join(partes[1:])
    hijos = [ui.span(etiqueta)]
    if autor:
        hijos.append(ui.span(autor, class_="sello-autor"))
    return ui.span(*hijos, class_="sello-draft")


def _bilingue(clave: str) -> str:
    """"Idioma / Language".

    Estas etiquetas viven en el `ui.sidebar(...)`, que se arma una sola vez
    antes de que exista el input de idioma, así que no pueden reaccionar al
    switch. Mostrar los dos idiomas es más útil que elegir uno: justamente el
    selector de idioma tiene que entenderlo alguien que no lee el idioma
    actual.
    """
    es, en = t(clave, "es"), t(clave, "en")
    return es if es == en else f"{es} / {en}"


def _cabecera_grafico(titulo: str, subtitulo: str):
    return ui.card_header(ui.div(titulo), ui.span(subtitulo, class_="grafico-sub"))


# --------------------------------------------------------------------------- #
# Datos: se leen una vez por proceso
# --------------------------------------------------------------------------- #
def _leer():
    """Carga los parquets. Devuelve DataFrames vacíos si todavía no hay ETL."""
    vacio = pd.DataFrame()
    try:
        ranking = pd.read_parquet(config.RANKING_PARQUET)
        glob = pd.read_parquet(config.GLOBAL_PARQUET)
        titulos = pd.read_parquet(config.TITULOS_PARQUET)
    except (FileNotFoundError, OSError) as exc:
        log.warning("No hay datos procesados (%s). Corré: python -m src.etl.pipeline", exc)
        return vacio, vacio, vacio, {}
    man = {}
    if config.MANIFEST_JSON.exists():
        try:
            man = json.loads(config.MANIFEST_JSON.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            # Un manifest corrupto no puede tumbar la app: los parquets están
            # bien y el tablero se puede dibujar sin la ficha de trazabilidad.
            log.warning("manifest.json ilegible; se sigue sin él")
    return ranking, glob, titulos, man


RANKING, GLOBAL, TITULOS, MANIFEST = _leer()
SEMANAS = sorted(RANKING["semana"].unique()) if not RANKING.empty else []
PAISES = sorted(RANKING["pais"].unique()) if not RANKING.empty else []


# --------------------------------------------------------------------------- #
# UI
# --------------------------------------------------------------------------- #
app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.input_select("lang", _bilingue("idioma"), choices=IDIOMAS, selected="es"),
        ui.input_switch("oscuro", _bilingue("modo_oscuro"), value=False),
        ui.hr(),
        ui.input_slider(
            "ventana",
            _bilingue("f_periodo"),
            min=4,
            max=max(len(SEMANAS), 4),
            # 52 semanas: un año móvil. Es la ventana que se reconoce sin que
            # haya que explicarla, y suaviza la estacionalidad de los estrenos
            # sin diluir la tendencia.
            value=min(52, len(SEMANAS)) or 4,
            step=4,
        ),
        ui.input_checkbox_group(
            "categorias",
            _bilingue("f_categoria"),
            choices={"Films": _bilingue("cat_films"), "TV": _bilingue("cat_tv")},
            selected=["Films", "TV"],
        ),
        ui.input_select(
            "grupo",
            _bilingue("f_region"),
            choices={
                "todos": _bilingue("f_paises_todos"),
                "hispano": "Hispano",
                "latam": "LATAM",
                "g7": "G7",
                "asia": "Asia-Pacífico / Asia-Pacific",
            },
            selected="todos",
        ),
        ui.input_selectize(
            "paises",
            _bilingue("f_paises"),
            choices=PAISES,
            multiple=True,
            options={"placeholder": _bilingue("f_paises_todos")},
        ),
        ui.hr(),
        ui.input_task_button(
            "refrescar", _bilingue("actualizar"), icon=icon_svg("rotate", height="0.8em")
        ),
        ui.output_ui("pie_sidebar"),
        width=272,
        open="desktop",
    ),
    ui.tags.script(_JS_TEMA),
    ui.div(
        ui.output_ui("cab_marca"),
        ui.output_ui("cab_meta"),
        class_="marca mb-2",
    ),
    ui.output_ui("fuentes"),
    kpis_ui("kpis"),
    ui.card(
        ui.card_header(ui.output_text("titulo_medidores")),
        ui.layout_column_wrap(
            output_widget("med_gusto", height="170px"),
            output_widget("med_alcance", height="170px"),
            output_widget("med_rotacion", height="170px"),
            output_widget("med_cobertura", height="170px"),
            width="13rem",
            gap="0.3rem",
            heights_equal="row",
        ),
        ui.div(ui.output_text("pie_medidores"), class_="medidores-pie"),
        class_="medidores-card mt-2",
    ),
    narrativa_ui("narrativa"),
    ui.output_ui("actos"),
    title=ui.output_text("titulo_pagina"),
    theme=TEMA,
    fillable=False,
)


# --------------------------------------------------------------------------- #
# Servidor
# --------------------------------------------------------------------------- #
def server(input, output, session):
    @reactive.calc
    def lang() -> str:
        return input.lang() or "es"

    @reactive.calc
    def tk() -> dict:
        return tema(bool(input.oscuro()))

    @reactive.effect
    def _sincronizar_tema():
        asyncio.create_task(
            session.send_custom_message("set-theme", "dark" if input.oscuro() else "light")
        )

    # --- Datos recargables ------------------------------------------------
    recarga = reactive.value(0)

    @reactive.calc
    def datos():
        recarga()  # dependencia explícita: el botón fuerza una relectura
        return _leer()

    # ----------------------------------------------------------------- #
    # Filtros
    # ----------------------------------------------------------------- #
    @reactive.effect
    @reactive.event(input.grupo)
    def _aplicar_grupo():
        """La selección rápida escribe en el selectize, no lo reemplaza.

        Así queda claro qué países entraron y se puede sacar uno sin perder el
        resto. Un grupo que filtrara por su cuenta, en paralelo al selector,
        dejaría dos verdades sobre la misma pregunta.
        """
        grupo = input.grupo()
        if grupo == "todos":
            ui.update_selectize("paises", selected=[])
            return
        disponibles = [p for p in GRUPOS_PAISES.get(grupo, []) if p in PAISES]
        ui.update_selectize("paises", selected=disponibles)

    @reactive.calc
    def semanas_filtro() -> list:
        if not SEMANAS:
            return []
        return SEMANAS[-int(input.ventana()):]

    @reactive.calc
    def ranking_filtrado() -> pd.DataFrame:
        ranking = datos()[0]
        if ranking.empty:
            return ranking
        df = ranking[ranking["semana"].isin(semanas_filtro())]
        cats = list(input.categorias() or [])
        if cats:
            df = df[df["categoria"].isin(cats)]
        elegidos = list(input.paises() or [])
        if elegidos:
            df = df[df["pais"].isin(elegidos)]
        return df

    @reactive.calc
    def ranking_previo() -> pd.DataFrame:
        """La misma cantidad de semanas, inmediatamente antes de la ventana.

        Es lo que hace comparable el delta de los KPIs. Si no hay suficientes
        semanas previas se devuelve vacío y las tarjetas lo dicen, en vez de
        comparar contra una ventana más corta y llamarlo variación.
        """
        ranking = datos()[0]
        if ranking.empty:
            return ranking
        n = int(input.ventana())
        if len(SEMANAS) < 2 * n:
            return ranking.iloc[0:0]
        sem = SEMANAS[-2 * n:-n]
        df = ranking[ranking["semana"].isin(sem)]
        cats = list(input.categorias() or [])
        if cats:
            df = df[df["categoria"].isin(cats)]
        elegidos = list(input.paises() or [])
        if elegidos:
            df = df[df["pais"].isin(elegidos)]
        return df

    @reactive.calc
    def global_filtrado() -> pd.DataFrame:
        glob = datos()[1]
        if glob.empty:
            return glob
        df = glob[glob["semana"].isin(semanas_filtro())]
        cats = list(input.categorias() or [])
        if cats:
            df = df[df["tipo"].isin(cats)]
        return df

    # ----------------------------------------------------------------- #
    # Encabezado
    # ----------------------------------------------------------------- #
    @render.text
    def titulo_pagina():
        return t("app_titulo", lang())

    @render.ui
    def cab_marca():
        lg = lang()
        return ui.div(
            _LOGO,
            ui.div(
                ui.div(t("app_titulo", lg), _sello_draft(), class_="app-titulo"),
                ui.div(t("app_subtitulo", lg), class_="app-sub"),
            ),
            class_="marca",
        )

    @render.ui
    def cab_meta():
        lg = lang()
        ranking = ranking_filtrado()
        if ranking.empty:
            return ui.div()
        sem = semanas_filtro()
        piezas = [
            (t("meta_periodo", lg),
             f"{min(sem).strftime('%m/%Y')} – {max(sem).strftime('%m/%Y')}"),
            (t("meta_paises", lg), metrics.fmt_entero(ranking["pais"].nunique(), lg)),
            (t("meta_semanas", lg), metrics.fmt_entero(len(sem), lg)),
            (t("meta_datos_al", lg), max(sem).strftime("%d/%m/%Y")),
        ]
        return ui.div(
            *[ui.div(ui.tags.b(v), ui.span(k), class_="cab-dato") for k, v in piezas],
            class_="cab-meta",
        )

    @render.ui
    def fuentes():
        """Barra de chips con la fecha de cada fuente.

        Va arriba de todo porque la primera pregunta de cualquiera que mira un
        tablero es de cuándo son los datos.
        """
        lg = lang()
        pasos = datos()[3].get("pasos") or {}
        chips = []
        for clave in ("ranking_paises", "enriquecimiento"):
            paso = pasos.get(clave)
            if not isinstance(paso, dict):
                continue
            publicado = paso.get("publicado_en") or paso.get("obtenido_en")
            fecha, estado, vieja = "—", None, False
            if publicado:
                d = _fecha_http(publicado)
                if d is None:
                    fecha = str(publicado)[:10]
                    estado = "fuente_al_dia"
                else:
                    fecha = d.strftime("%d/%m/%Y")
                    vieja = (dt.date.today() - d).days > config.SENAL_FUENTE_VIEJA_DIAS
                    estado = "fuente_congelada" if vieja else "fuente_al_dia"
            # Sin fecha no hay estado: un chip que dice "al día" junto a una
            # raya es una afirmación sin nada que la respalde, que es
            # exactamente lo que esta barra existe para no hacer.
            chips.append(
                ui.span(
                    ui.span(str(paso.get("fuente", clave)).split(" - ")[0],
                            class_="fuente-nombre"),
                    ui.span(fecha, class_="fuente-fecha"),
                    ui.span(t(estado, lg), class_="fuente-estado")
                    if estado
                    else ui.span(t("fuente_sin_fecha", lg), class_="fuente-estado"),
                    class_="fuente-chip" + (" fuente-chip-vieja" if vieja else ""),
                )
            )
        if not chips:
            return ui.div()
        return ui.div(
            ui.span(t("meta_fuente", lg), class_="fuentes-etiqueta"),
            *chips,
            class_="fuentes-barra",
        )

    @render.ui
    def pie_sidebar():
        lg = lang()
        paso = (datos()[3].get("pasos") or {}).get("ranking_paises") or {}
        obtenido = str(paso.get("obtenido_en") or "")[:10] or "—"
        return ui.p(
            f"{t('ultima_actualizacion', lg)}: {obtenido}",
            class_="small text-muted mb-0 mt-2",
        )

    # ----------------------------------------------------------------- #
    # KPIs y medidores
    # ----------------------------------------------------------------- #
    @reactive.calc
    def lista_kpis():
        return metrics.kpis(
            ranking_filtrado(), global_filtrado(), ranking_previo(), lang()
        )

    kpis_server("kpis", lista_kpis, tk, lang)

    @render.text
    def titulo_medidores():
        return t("tablero_senales", lang())

    @render.text
    def pie_medidores():
        return t("medidores_pie", lang())

    @reactive.calc
    def senales() -> dict:
        """Los cuatro números de los medidores, con su referencia."""
        ranking = ranking_filtrado()
        if ranking.empty:
            return {}
        idx = metrics.indice_gusto_local(ranking)
        gusto = float(idx["indice_local"].mean()) if not idx.empty else None

        previo = ranking_previo()
        idx_prev = metrics.indice_gusto_local(previo) if not previo.empty else None
        gusto_prev = (
            float(idx_prev["indice_local"].mean())
            if idx_prev is not None and not idx_prev.empty
            else None
        )

        ultima = ranking["semana"].max()
        foto = ranking[ranking["semana"] == ultima]
        alcance = None
        if not foto.empty:
            total = foto["pais"].nunique()
            top = foto.groupby("titulo", observed=True)["pais"].nunique().max()
            alcance = 100.0 * float(top) / total if total else None

        # Rotación: qué parte del Top 10 de la última semana no estaba la
        # semana anterior. Es la métrica que distingue un catálogo que se mueve
        # de uno que se estancó.
        rotacion = None
        semanas = sorted(ranking["semana"].unique())
        if len(semanas) >= 2:
            anteriores = set(ranking[ranking["semana"] == semanas[-2]]["clave"].dropna())
            actuales = set(foto["clave"].dropna())
            if actuales:
                rotacion = 100.0 * len(actuales - anteriores) / len(actuales)

        return {
            "gusto": gusto,
            "gusto_prev": gusto_prev,
            "alcance": alcance,
            "rotacion": rotacion,
            "cobertura": metrics.cobertura_enriquecimiento(ranking, datos()[2]),
        }

    @render_plotly
    def med_gusto():
        s = senales()
        return charts.medidor(
            s.get("gusto"), t("med_gusto", lang()), tk(),
            rango=(0, 1), referencia=s.get("gusto_prev"), decimales=3, lang=lang(),
        )

    @render_plotly
    def med_alcance():
        s = senales()
        return charts.medidor(
            s.get("alcance"), t("med_alcance", lang()), tk(),
            rango=(0, 100), sufijo="%", decimales=0, lang=lang(),
            # La banda marca dónde el catálogo global domina la semana. El
            # umbral sale de `config`, no de un criterio inventado acá.
            bandas=[(config.SENAL_ALCANCE_GLOBAL * 100, 100,
                     "rgba(250, 178, 25, 0.16)")],
        )

    @render_plotly
    def med_rotacion():
        s = senales()
        return charts.medidor(
            s.get("rotacion"), t("med_rotacion", lang()), tk(),
            rango=(0, 100), sufijo="%", decimales=0, lang=lang(),
        )

    @render_plotly
    def med_cobertura():
        s = senales()
        return charts.medidor(
            s.get("cobertura"), t("med_cobertura", lang()), tk(),
            rango=(0, 100), sufijo="%", decimales=1, lang=lang(),
            bandas=[(0, config.SENAL_COBERTURA_MINIMA, "rgba(179, 51, 47, 0.12)")],
        )

    # ----------------------------------------------------------------- #
    # Narrativa
    # ----------------------------------------------------------------- #
    @reactive.calc
    def hallazgos_calc():
        return narrative.hallazgos(
            ranking_filtrado(), global_filtrado(), datos()[2], lang()
        )

    narrativa_server("narrativa", hallazgos_calc, lang)

    # ----------------------------------------------------------------- #
    # Los tres actos
    # ----------------------------------------------------------------- #
    def _acto(clave: str):
        lg = lang()
        return ui.div(
            ui.div(t(clave, lg), class_="acto-titulo"),
            ui.div(t(f"{clave}_sub", lg), class_="acto-sub"),
            class_="acto",
        )

    @render.ui
    def actos():
        lg = lang()
        return ui.navset_card_tab(
            ui.nav_panel(
                _acto("tab_ahora"),
                ui.layout_columns(
                    ui.card(
                        _cabecera_grafico(t("g_top_global", lg),
                                          t("g_top_global_sub", lg)),
                        output_widget("g_top_global", height="380px"),
                        full_screen=True,
                    ),
                    ui.card(
                        _cabecera_grafico(t("g_numero_uno", lg),
                                          t("g_numero_uno_sub", lg)),
                        output_widget("g_lideres", height="380px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                ui.div(
                    ui.span(icon_svg("circle-info", height="0.9em"),
                            style="margin-right:.6rem;opacity:.7;"),
                    ui.span(t("aviso_top10", lg)),
                    class_="aviso-vacio mt-2",
                ),
                value="ahora",
            ),
            ui.nav_panel(
                _acto("tab_gusto"),
                ui.card(
                    _cabecera_grafico(t("g_ranking_gusto", lg),
                                      t("g_ranking_gusto_sub", lg)),
                    output_widget("g_ranking", height="520px"),
                    full_screen=True,
                ),
                ui.layout_columns(
                    ui.card(
                        _cabecera_grafico(t("g_evolucion", lg),
                                          t("g_evolucion_sub", lg)),
                        output_widget("g_evolucion", height="380px"),
                        full_screen=True,
                    ),
                    ui.card(
                        _cabecera_grafico(t("g_cuota_local", lg),
                                          t("g_cuota_local_sub", lg)),
                        output_widget("g_cuota", height="380px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                value="gusto",
            ),
            ui.nav_panel(
                _acto("tab_titulos"),
                ui.layout_columns(
                    ui.card(
                        _cabecera_grafico(t("g_permanencia", lg),
                                          t("g_permanencia_sub", lg)),
                        output_widget("g_permanencia", height="460px"),
                        full_screen=True,
                    ),
                    ui.card(
                        _cabecera_grafico(t("g_alcance_horas", lg),
                                          t("g_alcance_horas_sub", lg)),
                        output_widget("g_alcance", height="460px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                ui.card(
                    ui.card_header(t("g_tabla_titulos", lg)),
                    ui.output_data_frame("tabla_titulos"),
                    full_screen=True,
                ),
                value="titulos",
            ),
            ui.nav_panel(
                ui.div(ui.div(t("tab_calidad", lg), class_="acto-titulo"), class_="acto"),
                calidad_ui("calidad"),
                value="calidad",
            ),
            id="acto",
        )

    # --- Figuras -------------------------------------------------------- #
    @render_plotly
    def g_top_global():
        glob = global_filtrado()
        if glob.empty:
            return charts.vacio(tk(), lang(), 380)
        return charts.top_global(
            glob[glob["semana"] == glob["semana"].max()], tk(), lang()
        )

    @render_plotly
    def g_lideres():
        ranking = ranking_filtrado()
        if ranking.empty:
            return charts.vacio(tk(), lang(), 380)
        ultima = ranking["semana"].max()
        foto = ranking[(ranking["semana"] == ultima) & (ranking["puesto"] == 1)]
        return charts.lideres_por_pais(foto, tk(), lang())

    @reactive.calc
    def ranking_sin_filtro_pais() -> pd.DataFrame:
        """Igual que `ranking_filtrado` pero con todos los países.

        El índice de gusto propio se calcula contra el mundo, no contra la
        selección: medirlo con cinco países en el denominador daría otro número
        con el mismo nombre, que es la peor clase de error en un tablero.
        """
        ranking = datos()[0]
        if ranking.empty:
            return ranking
        df = ranking[ranking["semana"].isin(semanas_filtro())]
        cats = list(input.categorias() or [])
        if cats:
            df = df[df["categoria"].isin(cats)]
        return df

    @render_plotly
    def g_ranking():
        base = ranking_sin_filtro_pais()
        if base.empty:
            return charts.vacio(tk(), lang(), 520)
        return charts.ranking_gusto(
            metrics.ranking_paises_por_gusto(base), tk(), lang(),
            destacados=set(input.paises() or []),
        )

    @render_plotly
    def g_evolucion():
        base = ranking_sin_filtro_pais()
        if base.empty:
            return charts.vacio(tk(), lang(), 380)
        serie = metrics.indice_gusto_local(base)
        # Con 94 líneas el gráfico es un borrón, así que sin filtro hay que
        # elegir seis. "Los seis con más semanas de dato" parecía un criterio
        # pero no lo era: casi todos los países tienen las 52 semanas, el
        # empate lo resolvía el orden alfabético y el gráfico abría en
        # Argentina, Australia, Baréin y Bangladés. Se muestran los tres
        # extremos de cada punta del índice, que es exactamente lo que el
        # gráfico está comparando.
        elegidos = list(input.paises() or [])
        if not elegidos:
            orden = metrics.ranking_paises_por_gusto(base)
            elegidos = (
                orden.head(3)["pais"].tolist() + orden.tail(3)["pais"].tolist()
            )
        return charts.evolucion_gusto(serie[serie["pais"].isin(elegidos)], tk(), lang())

    @render_plotly
    def g_cuota():
        ranking = ranking_filtrado()
        if ranking.empty:
            return charts.vacio(tk(), lang(), 380)
        return charts.cuota_local(metrics.cuota_local(ranking, datos()[2]), tk(), lang())

    @render_plotly
    def g_permanencia():
        ranking = ranking_filtrado()
        if ranking.empty:
            return charts.vacio(tk(), lang(), 460)
        return charts.permanencia(metrics.permanencia(ranking), tk(), lang())

    @reactive.calc
    def titulos_con_alcance() -> pd.DataFrame:
        """Un título por fila, con su alcance máximo y sus horas globales.

        Las horas salen del archivo global, que es el único que las publica: el
        de países trae puestos y nada más. Se suman las horas de todas las
        semanas del título dentro de la ventana.
        """
        ranking = ranking_filtrado()
        if ranking.empty:
            return pd.DataFrame()

        alcance = metrics.alcance_por_titulo(ranking)
        por_titulo = (
            alcance.groupby(["titulo", "categoria"], observed=True)["alcance"]
            .max().reset_index()
        )
        perm = metrics.permanencia(ranking)[
            ["titulo", "categoria", "semanas", "paises", "mejor_puesto"]
        ]
        salida = por_titulo.merge(perm, on=["titulo", "categoria"], how="left")

        glob = global_filtrado()
        if not glob.empty:
            horas = (
                glob.groupby(["titulo", "tipo"], observed=True)["horas_vistas"]
                .sum(min_count=1).reset_index().rename(columns={"tipo": "categoria"})
            )
            salida = salida.merge(horas, on=["titulo", "categoria"], how="left")

        titulos = datos()[2]
        if not titulos.empty:
            cols = [c for c in
                    ("titulo", "categoria", "genero_principal", "anio", "pais_origen")
                    if c in titulos.columns]
            salida = salida.merge(
                titulos[cols].drop_duplicates(["titulo", "categoria"]),
                on=["titulo", "categoria"], how="left",
            )
        return salida

    @render_plotly
    def g_alcance():
        return charts.alcance_vs_horas(titulos_con_alcance(), tk(), lang())

    @render.data_frame
    def tabla_titulos():
        lg = lang()
        df = titulos_con_alcance()
        if df.empty:
            return render.DataGrid(pd.DataFrame({t("sin_datos", lg): []}))

        vista = df.sort_values("semanas", ascending=False).head(400)
        salida = pd.DataFrame({
            t("eje_titulo", lg): vista["titulo"],
            t("eje_categoria", lg): [categoria_label(c, lg) for c in vista["categoria"]],
            t("eje_semanas", lg): vista["semanas"],
            t("eje_paises", lg): vista["paises"],
            t("eje_puesto", lg): vista["mejor_puesto"],
            t("eje_alcance", lg): [
                metrics.fmt_pct(v * 100, 1, lg) if pd.notna(v) else "—"
                for v in vista["alcance"]
            ],
        })
        if "horas_vistas" in vista.columns:
            salida[t("eje_horas", lg)] = [
                metrics.fmt_compacto(v, lg) if pd.notna(v) else "—"
                for v in vista["horas_vistas"]
            ]
        if "genero_principal" in vista.columns:
            salida[t("eje_genero", lg)] = [
                genero_label(g, lg) if pd.notna(g) else "—"
                for g in vista["genero_principal"]
            ]
        if "anio" in vista.columns:
            salida[t("eje_anio", lg)] = [
                str(int(a)) if pd.notna(a) else "—" for a in vista["anio"]
            ]
        return render.DataGrid(salida, filters=True, height="520px")

    # ----------------------------------------------------------------- #
    # Calidad de datos
    # ----------------------------------------------------------------- #
    calidad_server(
        "calidad",
        lambda: datos()[3],
        lambda: metrics.cobertura_enriquecimiento(ranking_filtrado(), datos()[2]),
        lang,
    )

    # ----------------------------------------------------------------- #
    # Refresco del ETL
    # ----------------------------------------------------------------- #
    @reactive.extended_task
    async def tarea_etl():
        """El ETL corre fuera del hilo reactivo.

        Son tres descargas y, con key de TMDB, miles de consultas: en el hilo
        de la sesión bloquearía la app entera para todos los visitantes.
        """
        return await asyncio.to_thread(pipeline.run_etl)

    @reactive.effect
    @reactive.event(input.refrescar)
    def _disparar_etl():
        if not config.ETL_EN_VIVO:
            ui.notification_show(
                "ETL deshabilitado (GTI_ETL_EN_VIVO=0)", type="warning", duration=6
            )
            return
        tarea_etl()

    @reactive.effect
    def _al_terminar_etl():
        try:
            resultado = tarea_etl.result()
        except SilentException:
            # La tarea todavía no corrió. Shiny usa esta excepción para cortar
            # el efecto sin ruido; atraparla con el `except Exception` de abajo
            # convertía cada arranque en un cartel rojo de error.
            return
        except pipeline.ETLEnCurso:
            ui.notification_show(
                "Ya hay un ETL corriendo. Probá de nuevo en unos minutos.",
                type="warning", duration=8,
            )
            return
        except Exception as exc:  # noqa: BLE001
            # Un fallo del ETL no puede tumbar la sesión de todos: se avisa y
            # el tablero sigue mostrando los datos que ya tenía.
            log.warning("El ETL falló: %s", exc)
            ui.notification_show(
                f"El ETL falló: {type(exc).__name__}", type="error", duration=10
            )
            return
        if resultado is None:
            return
        recarga.set(recarga() + 1)
        ui.notification_show("Datos actualizados", type="message", duration=5)


app = App(app_ui, server)
