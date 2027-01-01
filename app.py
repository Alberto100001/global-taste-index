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
import os
import re
from urllib.parse import parse_qs

import pandas as pd
from faicons import icon_svg
from shiny import App, reactive, render, ui
from shiny.types import SilentException
from shinywidgets import output_widget, render_plotly
from starlette.responses import HTMLResponse

from src import charts, config, datos_remotos, metrics, narrative
from src.etl import pipeline
from src.i18n import IDIOMAS, categoria_label, genero_label, pais_label, t
from src.modules.data_quality import _fecha_http, calidad_server, calidad_ui
from src.modules.kpis import kpis_server, kpis_ui
from src.modules.narrative_panel import narrativa_server, narrativa_ui
from src.modules.inicio import inicio_server, inicio_ui
from src.modules.modelo_panel import modelo_server, modelo_ui
from src.modules.trivia_panel import trivia_server, trivia_ui
from src.modules.presentacion import laminas_server, laminas_ui
from src import theme
from src.theme import (
    CLARO, FUENTE, LAMINA, MARCA_NAVY, MARCA_ROJO, OSCURO, tema,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
log = logging.getLogger("app")

# Selecciones rápidas de países. No son regiones geográficas sino grupos de
# lectura: lo que alguien querría comparar de un saque.
GRUPOS_PAISES = {
    "hispano": list(config.HISPANOHABLANTES),
    "g7": ["United States", "United Kingdom", "France", "Germany", "Italy",
           "Japan", "Canada"],
    "asia": ["Japan", "South Korea", "Taiwan", "Thailand", "India",
             "Indonesia", "Philippines"],
    "latam": list(config.LATAM),
}


# --------------------------------------------------------------------------- #
# Tema
# --------------------------------------------------------------------------- #
_REGLAS_CSS = f"""
        /* Los tokens del tema, disponibles para el CSS de la página. Es la
           misma fuente que usan los gráficos: un color se escribe una vez. */
        :root {{ --gti-muted: {CLARO["muted"]};
                 --gti-ink: {CLARO["ink"]};
                 --gti-bueno: {CLARO["bueno"]};
                 --gti-malo: {CLARO["malo"]};
                 --gti-principal: {CLARO["principal"]};
                 --gti-acento: {CLARO["acento"]};
                 --gti-propio: {CLARO["propio"]};
                 --gti-comun: {CLARO["comun"]};
                 --gti-navy: {MARCA_NAVY};
                 --gti-rojo: {CLARO["rojo"]};
                 --lam-titular: {LAMINA["titular_size"]};
                 --lam-titular-peso: {LAMINA["titular_peso"]};
                 --lam-titular-lh: {LAMINA["titular_interlinea"]};
                 --lam-titular-tr: {LAMINA["titular_tracking"]};
                 --lam-rotulo: {LAMINA["rotulo_size"]};
                 --lam-rotulo-tr: {LAMINA["rotulo_tracking"]};
                 --lam-pie: {LAMINA["pie_size"]};
                 --lam-pie-lh: {LAMINA["pie_interlinea"]};
                 --lam-puntos: {LAMINA["puntos_size"]};
                 --lam-membrete: {LAMINA["membrete_size"]};
                 --lam-chapa: {LAMINA["chapa_size"]};
                 --lam-chapa-tr: {LAMINA["chapa_tracking"]};
                 --lam-tapa-w: {LAMINA["tapa_ancho"]};
                 --lam-tapa-h: {LAMINA["tapa_alto"]};
                 --lam-ficha-dato: {LAMINA["ficha_dato_size"]}; }}
        :root[data-bs-theme="dark"] {{ --gti-muted: {OSCURO["muted"]};
                 --gti-ink: {OSCURO["ink"]};
                 --gti-bueno: {OSCURO["bueno"]};
                 --gti-malo: {OSCURO["malo"]};
                 --gti-principal: {OSCURO["principal"]};
                 --gti-acento: {OSCURO["acento"]};
                 --gti-propio: {OSCURO["propio"]};
                 --gti-comun: {OSCURO["comun"]};
                                     --gti-rojo: {OSCURO["rojo"]}; }}
"""
_REGLAS_CSS += """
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
        .bslib-value-box .value-box-showcase { opacity: 1; }
        /* Heredaba el navy de la marca, que sobre el fondo oscuro da 1,42:1:
           los iconos estaban y no se veian. */
        .bslib-value-box.kpi-card .value-box-showcase { color: var(--gti-muted) !important; }
        .bslib-value-box.kpi-card .value-box-showcase svg,
        .bslib-value-box.kpi-card .value-box-showcase svg * { fill: currentColor !important; }

        /* --- Narrativa y gráficos --------------------------------------- */
        .narrativa-texto { padding: .4rem 1rem .2rem; font-size: .95rem;
                           line-height: 1.6; }
        .narrativa-texto p { margin-bottom: .7rem; }
        .narrativa-card .card-header { font-weight: 600; }
        /* La opacidad es una forma encubierta de bajar el contraste: .65
           sobre tinta al 100% da menos ratio que el token que el tema
           declara. Los textos secundarios usan el color, no la opacidad. */
        .grafico-sub { font-size: .78rem; opacity: 1; color: var(--gti-muted);
                       font-weight: 400;
                       display: block; margin-top: .1rem; }
        /* El card-header de bslib es flex sin wrap, asi que un subtitulo
           largo le come el ancho al titulo y lo parte en tres lineas
           ("Que rinde / aca y que / no"). El titulo no se achica; el
           subtitulo, que si puede romper, absorbe lo que sobra. */
        .card-header > div:first-child { flex: 0 0 auto; }
        .card-header > .grafico-sub { flex: 1 1 auto; min-width: 0; }
        /* Uno abajo del otro. Al lado, el subtitulo quedaba en una columna de
           tres palabras de ancho. */
        .card-header:has(> .grafico-sub) { display: block; }

        @media (max-width: 575px) {
          /* Tres tarjetas una dentro de otra se comían 116 de los 375 px. */
          .bslib-page-sidebar > .bslib-sidebar-layout > .main {
            padding-left: .8rem; padding-right: .8rem; }
          #actos > .card > .card-body { padding-left: .2rem;
                                        padding-right: .2rem; }
          .rec-ficha { align-items: flex-start !important; }
          .js-plotly-plot .ytick text { font-size: 11px !important; }
          .js-plotly-plot .legendtext { font-size: 11.5px !important; }
        }
        .inicio-mapa-caja { height: 470px; }
        /* Sin esto Plotly no ve el alto de la caja y dibuja siempre 360 px: le
           sobraba lugar en el monitor y se cortaba en el celular. */
        .inicio-mapa-caja .js-plotly-plot { height: 100%; }
        @media (max-width: 991px) { .inicio-mapa-caja { height: 56vw; } }
        @media (max-width: 575px) { .inicio-mapa-caja { height: 205px;
                                                        margin: 0 -.6rem; } }

        /* --- Medidores ---------------------------------------------------- */
        .medidores-card { margin-bottom: .7rem; }
        /* En pantalla tactil Plotly deja la barra de herramientas siempre
           visible, y en una aguja de 170 px tapa el titulo. No hay nada que
           hacer con zoom ni lazo sobre un medidor: se oculta. */
        /* En el resto de los graficos tapa la leyenda, y tampoco hay nada que
           hacer con ella: el zoom esta apagado en todos. */
        .js-plotly-plot .modebar { display: none !important; }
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

        /* El dato en pantalla no es el publicado: se dice, no se insinúa. */
        .aviso-dato { color: var(--gti-malo, #B3261E); }
        .tabla-calidad { font-size: .8rem; margin-bottom: 0; }
        .tabla-calidad th { font-weight: 600; opacity: .7; }

        /* --- Membrete: chapa de borrador y firma --------------------------
         * El rojo va como BLOQUE con texto blanco, no como texto sobre el
         * navy de la banda: ahí da 2,42:1 y no se leería. Blanco sobre rojo
         * da 4,79:1. */
        .membrete { display: inline-flex; align-items: center; gap: .5rem;
                    margin-left: .75rem; vertical-align: middle; }
        .sello-chapa {
          padding: .14rem .5rem; border-radius: 3px;
          font-size: var(--lam-chapa); font-weight: 800;
          letter-spacing: var(--lam-chapa-tr);
          text-transform: uppercase; white-space: nowrap;
          color: #ffffff; background: var(--gti-rojo);
        }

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

        /* ================================================================= *
         * ROUND 2 - "Pieza ejecutiva"
         * "Si yo comparto esta pantalla en una reunion, lo primero que ve el
         * cliente es la cocina." La cocina se esconde; lo que queda es una
         * pieza con jerarquia, aire y escala de presentacion.
         * ================================================================= */
        body { background: var(--bs-body-bg); }
        .bslib-page-sidebar > .bslib-sidebar-layout > .main { padding-top: 0; }

        /* --- La franja que une este tablero con el sitio de Alberto -------
         * Mismo color que el encabezado de su página de inicio, en claro y en
         * oscuro. El alto está reservado para que la portada no salte cuando
         * llega el texto. */
        .navbar:has(#franja) { background: #cfe2cf !important; padding: 0;
                               min-height: 44px; border: 0; }
        .navbar:has(#franja) .container-fluid { padding: 0 1.75rem; }
        .navbar:has(#franja) .bslib-page-title,
        .navbar:has(#franja) .navbar-brand { flex: 1 1 100%; margin: 0;
                               padding: 0; white-space: normal; }
        #franja { color: #15231c; width: 100%; }
        .franja { display: flex; justify-content: space-between; width: 100%;
                  gap: .4rem 1.5rem; font-size: 1rem; line-height: 1.25; }
        .franja a { color: inherit; text-decoration: none; min-height: 44px;
                    display: inline-flex; align-items: center;
                    gap: .4rem .75rem; }
        .franja a:hover { text-decoration: underline;
                          text-underline-offset: 4px; }
        .franja a:focus-visible { outline: 3px solid #15231c;
                                  outline-offset: -4px; }
        @media (max-width: 760px) {
          .navbar:has(#franja) .container-fluid { padding: 0 1rem; }
          .franja { font-size: .9rem; gap: .5rem; }
          .franja a { white-space: nowrap; }
          .franja span { display: none; }
        }

        /* --- La banda de apertura ---------------------------------------- */
        .banda { background: #1F3864; color: #f3f5f9;
                 margin: -1rem -1rem 0; padding: 1.5rem 2rem 1.7rem;
                 border-radius: 0 0 .9rem .9rem; }
        :root[data-bs-theme="dark"] .banda { background: #16233d; }
        .banda-fila { display: flex; align-items: flex-start; gap: 1.5rem;
                      flex-wrap: wrap; }
        .banda-marca { display: flex; align-items: center; gap: .8rem; }
        .banda-marca .marca-logo { width: 40px; height: 40px; flex: 0 0 40px; }
        /* El logo lleva el navy de marca adentro: sobre la banda navy
           desaparece. Se le saca el fondo y queda el dibujo. */
        .banda-marca .marca-logo rect:first-child { fill: rgba(255,255,255,.10); }
        .banda-titulo { font-size: 1.3rem; font-weight: 600;
                        letter-spacing: -.02em; line-height: 1.15; }
        .banda-sub { font-size: .8rem; opacity: .68; margin-top: .12rem; }
        .banda-meta { display: flex; gap: 1.8rem; margin-left: auto;
                      flex-wrap: wrap; }
        .banda-dato { line-height: 1.25; white-space: nowrap; }
        .banda-dato b { display: block; font-size: 1rem; font-weight: 600;
                        font-variant-numeric: tabular-nums; }
        .banda-dato span { font-size: .68rem; opacity: .6;
                           text-transform: uppercase; letter-spacing: .07em; }
        /* La frase: una sola linea, tamanio de titular. Es lo que el CRO dice
           en voz alta cuando comparte la pantalla. */
        .banda-frase { font-size: 1.35rem; font-weight: 300; line-height: 1.45;
                       letter-spacing: -.012em; margin-top: 1.1rem;
                       max-width: 78ch; opacity: .95; }
        @media (max-width: 767px) {
          .banda { margin: -1rem -.6rem 0; padding: 1.1rem 1rem 1.3rem; }
          .banda-meta { margin-left: 0; gap: 1.1rem; }
          .banda-frase { font-size: 1.05rem; }
        }

        /* --- Aire abajo de la lamina -------------------------------------- */
        /* La presentacion vive debajo del encabezado y los filtros, que
           suman 461 px. Al pasar de lamina la pagina se encuadra sola, pero
           sin este margen el scroll se queda corto —medido: llegaba a 325 de
           los 398 que hacen falta— y la lamina mas alta quedaba cortada 73 px
           abajo. Con el margen, cualquier lamina puede subir hasta el tope.

           No esconde ni achica nada: el tablero y los filtros siguen enteros
           y a un scroll de distancia. Y el boton "Pantalla completa" de la
           barra de la lamina sigue siendo el camino corto. */
        /* La aclaracion que va pegada al titular: "por que Japon y no
           Argentina". Con filete a la izquierda para que se lea como una
           acotacion de quien presenta y no como parte del titular. */
        .lam-nota { font-size: .9rem; line-height: 1.5; opacity: .82;
                    margin: .55rem 0 1rem; padding-left: .8rem; max-width: 92ch;
                    border-left: 2px solid var(--gti-acento, #C27C21); }
        .lam-caja { margin-bottom: 26vh; }

        /* --- La barra de controles --------------------------------------- */
        .barra { padding: .9rem 0 .2rem; }
        .barra-controles { display: flex; align-items: flex-end; gap: .9rem;
                           flex-wrap: wrap; margin-bottom: .55rem; }
        .barra-controles .form-group,
        .barra-controles .shiny-input-container { margin-bottom: 0; }
        .barra-controles label { font-size: .66rem; font-weight: 600;
                                 text-transform: uppercase; letter-spacing: .07em;
                                 opacity: .55; margin-bottom: .2rem; }
        .barra-controles select.form-select { font-size: .88rem;
                                              padding: .32rem 2rem .32rem .6rem; }
        .barra-controles .selectize-input { font-size: .88rem;
                                            padding: .3rem .6rem; }

        /* --- Escala de presentacion -------------------------------------- */
        /* "En un proyector o en un Meet con pantalla compartida, los nombres
           de los titulos y los ejes no se leen." */
        .card-header { font-size: 1rem; font-weight: 600; }
        .grafico-sub { font-size: .8rem; }
        .kpi-valor { font-size: 1.75rem; }
        .bslib-value-box .value-box-title { font-size: .72rem;
                                            text-transform: uppercase;
                                            letter-spacing: .07em; opacity: .6; }
        .kpi-delta { font-size: .75rem; }
        .vineta-lista li { font-size: .95rem; line-height: 1.55;
                           margin-bottom: .75rem; }
        .narrativa-texto { font-size: 1rem; padding: .7rem 1.1rem .4rem; }

        /* El puntero de pestania deja de gritar. "Leias el gris de los chips
           antes que el texto negro de las vinietas, que es lo que importa." */
        .vineta-pestana { border: none; padding: 0; margin-left: .45rem;
                          text-transform: none; letter-spacing: 0;
                          font-size: .76rem; font-weight: 400; opacity: .45;
                          border-bottom: 1px dotted currentColor;
                          border-radius: 0; }

        /* --- Aire entre bloques ------------------------------------------- */
        .narrativa-card { margin-top: 1.1rem; }
        .medidores-card { margin-top: 1.1rem !important; margin-bottom: 1.1rem; }
        .bslib-value-box { margin-bottom: 0; }
        .card { box-shadow: 0 1px 2px rgba(11,11,11,.04); }
        .nav-tabs .nav-link { padding: .7rem 1.1rem; }

        /* El membrete dentro de la banda navy: la chapa roja sólida y la
         * firma en blanco. Es la única pieza de cromado que lleva el rojo del
         * dominio, y por eso funciona: si estuviera en todos lados, no
         * diría nada. */
        .banda .membrete { align-self: flex-start; margin-top: .25rem; }
        .banda .sello-chapa { background: var(--gti-rojo); color: #fff;
                              box-shadow: 0 0 0 1px rgba(255,255,255,.18); }
        /* El filete rojo del membrete: una línea arriba de la banda. Es lo
         * que convierte un encabezado en papel membretado. */
        .banda { border-top: 3px solid var(--gti-rojo); }

        /* ================================================================= *
         * LA PRESENTACION
         * Una lamina = una afirmacion = un grafico. Escala de sala, no de
         * monitor: el titular tiene que leerse desde el fondo.
         * ================================================================= */
        .banda-conmutar { margin-left: 1.1rem; align-self: center;
                          background: rgba(255,255,255,.12);
                          border: 1px solid rgba(255,255,255,.28);
                          color: #f3f5f9; font-size: .78rem;
                          padding: .32rem .85rem; white-space: nowrap; }
        .banda-conmutar:hover { background: rgba(255,255,255,.22);
                                color: #fff; border-color: rgba(255,255,255,.45); }

        /* El filete rojo también en pantalla. El archivo descargado lo
         * tenía en cada lámina y la presentación en vivo no: la misma pieza
         * no puede tener dos diseños según de dónde salga. */

        /* ---------------- La portada ---------------- */
        /* La banda y los filtros no van en la portada: es una página de
         * entrada, no un tablero. Se ocultan con `:has()` mirando cuál es el
         * panel activo — el navset deja los tres en el DOM y sólo marca uno
         * con `.active`, así que no hace falta sincronizar ningún estado ni
         * mandar mensajes al navegador. */
        body:has(.tab-pane.active .inicio) .banda,
        body:has(.tab-pane.active .inicio) .barra { display: none; }

        .inicio-barra-sup { display: flex; align-items: center;
                            justify-content: space-between; gap: 1rem;
                            padding-top: 1.2rem; flex-wrap: wrap; }
        .inicio-barra-sup .membrete { margin: 0; }
        .inicio-idiomas { display: flex; gap: .25rem; }
        .inicio-idioma { font-size: .72rem; font-weight: 700; letter-spacing: .08em;
                         padding: .25rem .6rem; border-radius: 3px; cursor: pointer;
                         border: 1px solid var(--bs-border-color);
                         background: transparent; color: var(--gti-muted); }
        .inicio-idioma.es-actual { background: var(--gti-navy); color: #fff;
                                   border-color: var(--gti-navy); }

        /* --- Jerarquía editorial (round 7) --------------------------- */
        /* "Lo escaneo, y veo cuatro bloques de texto gris del mismo tamaño."
         * El titular crece, el número se vuelve protagonista, y el rojo
         * vuelve a aparecer en vez de salir una sola vez. */
        .inicio-titulo { font-size: clamp(2.6rem, 6.5vw, 5rem); font-weight: 300;
                         line-height: 1.02; letter-spacing: -.04em;
                         margin: 0 0 1.4rem; }
        .inicio-bajada { font-size: clamp(1.2rem, 2.3vw, 1.75rem); font-weight: 300;
                         line-height: 1.38; max-width: 30ch; margin: 0; }
        .inicio-h2 { position: relative; padding-left: 1rem; }
        .inicio-h2::before { content: ""; position: absolute; left: 0; top: .1em;
                             width: 3px; height: 1em; background: var(--gti-rojo); }

        /* El dato de la semana. Era el componente "alerta" de Bootstrap:
         * gris, con una barra al costado. El dato más fresco de la página no
         * puede verse como una advertencia (round 8). */
        .inicio-vivo { margin-top: 2.4rem; padding: 1rem 1.2rem; border: none;
                       background: linear-gradient(90deg,
                            color-mix(in srgb, var(--gti-rojo) 9%, transparent),
                            transparent 72%);
                       border-left: 3px solid var(--gti-rojo);
                       font-size: 1.02rem; border-radius: 0 6px 6px 0; }

        /* --- La tira de carátulas (round 9, sin la marca ajena) ------- */
        .tira { overflow: hidden; padding: 2.2rem 0 .5rem;
                -webkit-mask-image: linear-gradient(90deg, transparent, #000 6%,
                                     #000 94%, transparent);
                mask-image: linear-gradient(90deg, transparent, #000 6%,
                             #000 94%, transparent); }
        .tira-pista { display: flex; gap: .6rem; }
        .tapa { width: 86px; aspect-ratio: 2/3; object-fit: cover; border-radius: 4px;
                flex: 0 0 auto; box-shadow: 0 2px 10px rgba(0,0,0,.14);
                transition: transform .18s ease; }
        .tapa:hover { transform: translateY(-5px) scale(1.03); }

        /* --- La escala --------------------------------------------- */
        .escala { margin: 2.6rem 0 2.2rem; }
        .esc-topes { display: flex; justify-content: space-between;
                     font-size: .7rem; font-weight: 700; letter-spacing: .07em;
                     text-transform: uppercase; color: var(--gti-muted);
                     margin-bottom: .7rem; }
        .esc-pista { position: relative; height: 126px; }
        .esc-via { position: absolute; top: 0; left: 0; right: 0; height: 6px;
                   border-radius: 3px; background: var(--bs-secondary-bg); }
        .esc-tramo { position: absolute; top: 0; height: 6px; border-radius: 3px;
                     background: linear-gradient(90deg, var(--gti-comun),
                                                 var(--gti-propio)); }
        .esc-latam { position: absolute; top: -5px; height: 16px; border-radius: 3px;
                     background: color-mix(in srgb, var(--gti-rojo) 24%, transparent);
                     border-left: 2px solid var(--gti-rojo);
                     border-right: 2px solid var(--gti-rojo); }
        .esc-marca { position: absolute; top: 0; transform: translateX(-50%);
                     display: flex; flex-direction: column; align-items: center; }
        .esc-aguja { width: 2px; height: 20px; background: var(--bs-body-color);
                     opacity: .55; }
        .esc-texto { text-align: center; margin-top: .3rem; white-space: nowrap; }
        .esc-cifra { font-size: 1.5rem; font-weight: 300; letter-spacing: -.02em;
                     line-height: 1.1; }
        .esc-et { font-size: .68rem; font-weight: 700; letter-spacing: .08em;
                  text-transform: uppercase; color: var(--gti-muted); }
        .esc-alto .esc-cifra { color: var(--gti-propio); }
        .esc-bajo .esc-cifra { color: var(--bs-body-color); }
        .esc-mid .esc-cifra { color: var(--gti-rojo); font-size: 1.15rem; }
        .esc-prom .esc-cifra { font-size: 1.15rem; }
        /* Las dos marcas del medio caen cerca y se pisarían. */
        /* Promedio y LATAM caen a menos de cuatro centésimas: con las dos
         * marcas a la misma altura, las etiquetas se pisan. LATAM baja un
         * escalón y su aguja se estira para seguir señalando su punto. */
        .esc-mid .esc-aguja { height: 76px; }
        /* Y esa aguja larga atravesaba el rotulo del promedio, que estaba
         * centrado en su punto. El del promedio arranca en su aguja y va hacia
         * la derecha; el del minimo termina en la suya y va hacia la izquierda.
         * LATAM baja por el hueco del medio. */
        .esc-prom { transform: none; align-items: flex-start; }
        .esc-prom .esc-texto { text-align: left; }
        .esc-bajo { transform: translateX(-100%); align-items: flex-end; }
        .esc-bajo .esc-texto { text-align: right; }
        @media (max-width: 575px) {
          .esc-prom .esc-et { white-space: normal; width: 5rem; }
        }
        .esc-lectura { margin-top: 1.4rem; }

        /* --- Aparición al entrar en pantalla (round 8) --------------- */
        /* Una sola técnica, 320 ms, una vez. Nada que rebote ni que siga al
         * scroll: el movimiento mal hecho se siente barato, y el riesgo
         * quedó anotado en el documento de los focus groups. */
        .revelar { opacity: 0; transform: translateY(14px);
                   transition: opacity .32s ease, transform .32s ease; }
        .revelar.visible { opacity: 1; transform: none; }
        @media (prefers-reduced-motion: reduce) {
          .revelar, .revelar.visible { opacity: 1; transform: none;
                                       transition: none; }
          .tapa { transition: none; }
        }

        /* Las puertas, con estados de verdad (round 8). */
        .inicio-puerta { transition: transform .16s ease, box-shadow .16s ease,
                                     border-color .16s ease; }
        .inicio-puerta:hover { transform: translateY(-3px);
                               box-shadow: 0 10px 28px rgba(0,0,0,.13); }
        .inicio-puerta-secundaria:hover { border-color: var(--gti-navy); }
        .inicio-puerta:active { transform: translateY(-1px); }
        .inicio-idioma { transition: background .15s ease, color .15s ease; }


        /* --- La vista del modelo ------------------------------------- */
        .modelo { max-width: 60rem; margin: 0 auto; padding: 1.5rem 1.2rem 4rem; }
        .mod-hero { padding: 1rem 0 2rem;
                    border-bottom: 1px solid var(--bs-border-color); }
        .mod-rotulo { font-size: .72rem; font-weight: 700; letter-spacing: .12em;
                      text-transform: uppercase; color: var(--gti-rojo);
                      margin-bottom: .7rem; }
        .mod-titulo { font-size: clamp(1.9rem, 4vw, 2.9rem); font-weight: 300;
                      letter-spacing: -.03em; line-height: 1.08; margin: 0 0 1rem; }
        .mod-bajada { font-size: 1.1rem; line-height: 1.5; font-weight: 350;
                      max-width: 54ch; margin: 0; }
        .mod-bloque { padding: 2.2rem 0;
                      border-bottom: 1px solid var(--bs-border-color); }
        .mod-final { border-bottom: none; }
        .mod-h2 { font-size: .78rem; font-weight: 700; letter-spacing: .12em;
                  text-transform: uppercase; color: var(--gti-muted);
                  margin: 0 0 1rem; position: relative; padding-left: 1rem; }
        .mod-h2::before { content: ""; position: absolute; left: 0; top: .1em;
                          width: 3px; height: 1em; background: var(--gti-rojo); }
        .mod-parrafo { font-size: 1rem; line-height: 1.6; max-width: 62ch;
                       font-weight: 350; }
        .mod-aviso { font-size: .9rem; line-height: 1.55; max-width: 62ch;
                     color: var(--gti-muted); margin-top: 1rem;
                     padding-left: .9rem;
                     border-left: 2px solid var(--bs-border-color); }

        .mod-kpis { display: flex; gap: 2.5rem; flex-wrap: wrap;
                    margin: 1.6rem 0 .5rem; }
        .mod-kpis-chicos { gap: 2rem; margin-top: 1.2rem; }
        .mod-kpi-num { font-size: 2rem; font-weight: 300; letter-spacing: -.02em;
                       line-height: 1.1; }
        .mod-kpis-chicos .mod-kpi-num { font-size: 1.4rem; }
        .mod-kpi-et { font-size: .72rem; font-weight: 700; letter-spacing: .09em;
                      text-transform: uppercase; color: var(--gti-muted);
                      margin-top: .2rem; }
        .mod-kpi-contra { font-size: .78rem; color: var(--gti-muted);
                          margin-top: .25rem; font-style: italic; }

        .mod-tabla { width: 100%; border-collapse: collapse; margin-top: 1.2rem;
                     font-size: .92rem; }
        .mod-tabla th { font-size: .68rem; font-weight: 700; letter-spacing: .08em;
                        text-transform: uppercase; color: var(--gti-muted);
                        text-align: left; padding: .4rem .5rem;
                        border-bottom: 1px solid var(--bs-border-color); }
        .mod-tabla td { padding: .4rem .5rem;
                        border-bottom: 1px solid var(--bs-border-color); }
        .mod-td-puesto { width: 2rem; color: var(--gti-muted); font-weight: 600; }
        .mod-td-cat { width: 5rem; font-size: .8rem; color: var(--gti-muted); }
        .mod-td-barra { width: 42%; }
        .mod-td-p { width: 3.5rem; text-align: right; font-weight: 600;
                    font-variant-numeric: tabular-nums; }
        .mod-barra { height: 7px; border-radius: 4px;
                     background: var(--bs-secondary-bg); overflow: hidden; }
        .mod-barra-relleno { height: 100%; border-radius: 4px;
                             background: var(--gti-principal); }
        .mod-fila-alta .mod-barra-relleno { background: var(--gti-bueno, #1F6B3A); }
        .mod-fila-baja .mod-barra-relleno { background: var(--gti-malo, #B4352F); }
        .mod-fila-alta .mod-td-p { color: var(--gti-bueno, #1F6B3A); }
        .mod-fila-baja .mod-td-p { color: var(--gti-malo, #B4352F); }
        .mod-num { text-align: right; font-variant-numeric: tabular-nums; }
        .mod-sig { text-align: center; }
        .mod-tabla-coef { font-size: .88rem; }


        /* --- La trivia ----------------------------------------------- */
        .triv { max-width: 44rem; margin: 0 auto; padding: 2.5rem 1.2rem 4rem; }
        .triv-rotulo { font-size: .72rem; font-weight: 700; letter-spacing: .12em;
                       text-transform: uppercase; color: var(--gti-rojo);
                       margin-bottom: .7rem; }
        .triv-titulo { font-size: clamp(1.7rem, 3.4vw, 2.5rem); font-weight: 300;
                       letter-spacing: -.03em; line-height: 1.12; margin: 0 0 1rem; }
        .triv-bajada { font-size: 1.05rem; line-height: 1.55; font-weight: 350;
                       max-width: 46ch; margin: 0 0 2rem; }
        .triv-cabecera { margin-bottom: 1.8rem; }
        .triv-progreso { font-size: .7rem; font-weight: 700; letter-spacing: .1em;
                         text-transform: uppercase; color: var(--gti-muted);
                         margin-bottom: .5rem; }
        .triv-barra { height: 2px; background: var(--bs-border-color); }
        .triv-barra-relleno { height: 100%; background: var(--gti-rojo);
                              transition: width .25s ease; }
        /* --- lo que le da aire de juego ---------------------------- */
        .triv-cabecera-linea { display: flex; align-items: baseline;
                               justify-content: space-between; gap: 1rem; }
        .triv-icono { width: 24px; height: 24px; }
        .triv-emblema { color: var(--gti-rojo); margin-bottom: 1rem; }
        .triv-icono-portada { width: 40px; height: 40px; }
        .triv-icono-medalla { width: 34px; height: 34px; }
        .triv-chapa { flex: 0 0 auto; width: 42px; height: 42px;
                      border-radius: 10px; display: grid; place-items: center;
                      color: var(--gti-rojo);
                      background: color-mix(in srgb, var(--gti-rojo) 14%,
                                            transparent);
                      border: 1px solid color-mix(in srgb, var(--gti-rojo) 30%,
                                                  transparent); }
        .triv-enunciado { display: flex; gap: .9rem; align-items: flex-start;
                          margin-bottom: 1.6rem; }
        .triv-enunciado .triv-pregunta { margin: 0; padding-top: .15rem; }
        .triv-racha { display: inline-flex; align-items: center; gap: .3rem;
                      font-size: .7rem; font-weight: 700; letter-spacing: .08em;
                      text-transform: uppercase; color: var(--gti-acento);
                      margin-bottom: .5rem; }
        .triv-racha svg { width: 14px; height: 14px; }
        .triv-casilleros { display: flex; gap: 4px; }
        .triv-casilleros-portada { margin: 1.6rem 0 2rem; }
        .triv-casilla { flex: 1 1 0; height: 6px; border-radius: 2px;
                        background: var(--bs-border-color);
                        transition: background .2s ease, box-shadow .2s ease; }
        .triv-casilla-bien { background: var(--gti-bueno, #1F6B3A); }
        .triv-casilla-mal { background: var(--gti-malo, #B4352F); }
        .triv-casilla-aca { background: var(--gti-rojo);
                            box-shadow: 0 0 0 2px color-mix(in srgb,
                                        var(--gti-rojo) 28%, transparent); }
        /* `margin` y no el `gap` del flex: Shiny envuelve el contenido del
           boton, asi que la letra y el texto no son hermanos del flex y el
           gap no los separa. Se veia "AEcuador". */
        .triv-letra { flex: 0 0 auto; margin-right: .7rem;
                      vertical-align: middle; width: 1.55rem; height: 1.55rem;
                      border-radius: 50%; display: inline-grid;
                      place-items: center; font-size: .72rem; font-weight: 700;
                      border: 1px solid var(--bs-border-color);
                      color: var(--gti-muted); }
        .triv-op:hover .triv-letra { border-color: var(--gti-principal);
                                     color: var(--gti-principal); }
        .triv-op-buena .triv-letra { border-color: var(--gti-bueno, #1F6B3A);
                                     background: var(--gti-bueno, #1F6B3A);
                                     color: #fff; }
        .triv-op-mala .triv-letra { border-color: var(--gti-malo, #B4352F);
                                    background: var(--gti-malo, #B4352F);
                                    color: #fff; }
        .triv-op-texto { flex: 1 1 auto; }
        .triv-anillo-caja { position: relative; width: 130px; height: 130px;
                            flex: 0 0 auto; color: var(--gti-rojo); }
        .triv-anillo { width: 130px; height: 130px; }
        .triv-anillo-centro { position: absolute; inset: 0; display: grid;
                              place-content: center; text-align: center;
                              line-height: 1; }
        .triv-anillo-n { font-size: 2.3rem; font-weight: 250;
                         color: var(--gti-ink); }
        .triv-anillo-de { font-size: .8rem; color: var(--gti-muted);
                          margin-top: .25rem; }
        .triv-final-fila { display: flex; gap: 2rem; align-items: center;
                           flex-wrap: wrap; }
        .triv-final-texto { flex: 1 1 260px; }
        .triv-veredicto { display: flex; align-items: center; gap: .4rem; }
        .triv-icono-veredicto { width: 16px; height: 16px; }
        .triv-pregunta { font-size: clamp(1.25rem, 2.4vw, 1.7rem); font-weight: 350;
                         line-height: 1.3; letter-spacing: -.015em;
                         margin: 0 0 1.8rem; }
        .triv-opciones { display: flex; flex-direction: column; gap: .6rem; }
        .triv-op, .triv-op-oculta {
            display: block; width: 100%; text-align: left;
            padding: .85rem 1.1rem; font-size: 1rem; font-weight: 400;
            border: 1px solid var(--bs-border-color); border-radius: 7px;
            background: transparent; color: inherit;
            transition: border-color .15s, background .15s; }
        /* Más específico que `.btn` a propósito: Bootstrap deja los
           botones en inline-block y la letra se pegaba al texto. */
        .triv-opciones .btn.triv-op { display: flex; align-items: center;
                                      gap: .7rem; justify-content: flex-start;
                                      text-align: left; }
        /* El halo de foco de Bootstrap tapaba el borde verde o rojo: la
           opción contestada se veía igual que una opción cualquiera. */
        .triv-opciones .btn.triv-op-buena,
        .triv-opciones .btn.triv-op-mala { box-shadow: none; }
        .triv-op:hover { border-color: var(--gti-principal);
                         background: var(--bs-secondary-bg); }
        .triv-op-oculta { display: none; }
        .triv-op-buena { border-color: var(--gti-bueno, #1F6B3A);
                         background: color-mix(in srgb,
                             var(--gti-bueno, #1F6B3A) 12%, transparent); }
        .triv-op-mala { border-color: var(--gti-malo, #B4352F);
                        background: color-mix(in srgb,
                            var(--gti-malo, #B4352F) 12%, transparent); }
        .triv-op-gris { opacity: .45; }
        .triv-respuesta { margin-top: 1.8rem; padding-top: 1.5rem;
                          border-top: 1px solid var(--bs-border-color); }
        .triv-veredicto { font-size: .72rem; font-weight: 700;
                          letter-spacing: .12em; text-transform: uppercase;
                          margin-bottom: .6rem; }
        .triv-bien { color: var(--gti-bueno, #1F6B3A); }
        .triv-mal { color: var(--gti-malo, #B4352F); }
        .triv-dato { font-size: 1rem; line-height: 1.6; font-weight: 350;
                     margin: 0 0 1.4rem; }
        .triv-acciones { display: flex; gap: .8rem; align-items: center;
                         flex-wrap: wrap; }
        .triv-btn-principal { background: var(--gti-rojo); color: #fff;
                              border: none; border-radius: 6px;
                              padding: .6rem 1.4rem; font-size: .92rem;
                              font-weight: 600; letter-spacing: .01em; }
        .triv-btn-principal:hover { filter: brightness(1.1); color: #fff; }
        .triv-btn-link { background: transparent; border: none; padding: .6rem 0;
                         color: var(--gti-principal); font-size: .9rem;
                         font-weight: 500; }
        .triv-btn-link:hover { color: var(--gti-principal);
                               text-decoration: underline; }
        .triv-final { text-align: left; padding: 2rem 0; }
        .triv-marcador { font-size: clamp(2.4rem, 6vw, 4rem); font-weight: 200;
                         letter-spacing: -.04em; line-height: 1; }
        .triv-cierre { font-size: 1.05rem; line-height: 1.55; font-weight: 350;
                       max-width: 46ch; margin: 1rem 0 2rem; }
        /* Los filtros no pintan nada mientras alguien contesta, asi que se
           van. La BANDA se queda: es la que tiene el boton de volver a la
           portada, y ocultarla dejaria a la persona encerrada en el juego
           sin salida visible. Ya pasó una vez con el modo presentación. */
        body:has(.tab-pane.active .triv) .barra { display: none; }


        .cabecera-con-boton { display: flex; align-items: center;
                              justify-content: space-between; gap: 1rem; }
        .btn-bajar-csv { font-size: .78rem; font-weight: 500; padding: .25rem .7rem;
                         border: 1px solid var(--bs-border-color);
                         background: transparent; color: inherit; }
        .btn-bajar-csv:hover { border-color: var(--gti-principal);
                               color: var(--gti-principal); }

        .inicio { max-width: 62rem; margin: 0 auto; padding: 0 1.2rem 4rem; }
        .inicio-hero { padding: 2.5rem 0 3rem; border-bottom: 1px solid var(--bs-border-color); }
        .inicio-sobre { font-size: .72rem; font-weight: 700; letter-spacing: .12em;
                        text-transform: uppercase; color: var(--gti-rojo);
                        margin-bottom: 1rem; }
        .inicio-titulo { font-size: 3.4rem; font-weight: 300; line-height: 1.08;
                         letter-spacing: -.03em; margin: 0 0 1.2rem; }
        .inicio-bajada { font-size: 1.45rem; font-weight: 300; line-height: 1.45;
                         max-width: 38ch; color: var(--bs-body-color); margin: 0; }
        .inicio-bajada b { font-weight: 600; }
        .inicio-vivo { margin-top: 2.2rem; padding: .85rem 1.1rem;
                       border-left: 3px solid var(--gti-rojo);
                       background: var(--bs-secondary-bg); font-size: 1rem;
                       border-radius: 0 4px 4px 0; }

        .inicio-bloque { padding: 3rem 0; border-bottom: 1px solid var(--bs-border-color); }
        .inicio-final { border-bottom: none; }
        .inicio-h2 { font-size: .78rem; font-weight: 700; letter-spacing: .12em;
                     text-transform: uppercase; color: var(--gti-muted);
                     margin: 0 0 1.4rem; }
        .inicio-parrafo { font-size: 1.1rem; line-height: 1.65; max-width: 62ch;
                          font-weight: 350; }
        .inicio-nota { font-size: .85rem; color: var(--gti-muted); margin-top: 1.2rem; }
        .inicio-limite { font-size: .95rem; line-height: 1.6; max-width: 62ch;
                         color: var(--gti-muted); margin-top: 1rem;
                         padding-left: .9rem; border-left: 2px solid var(--bs-border-color); }

        .inicio-extremos { display: flex; align-items: stretch; gap: 2.5rem;
                           margin-top: 2rem; flex-wrap: wrap; }
        .inicio-regla { width: 1px; background: var(--bs-border-color); }
        .inicio-extremo { flex: 1 1 15rem; }
        .inicio-ext-rotulo { font-size: .72rem; font-weight: 700; letter-spacing: .1em;
                             text-transform: uppercase; color: var(--gti-muted); }
        .inicio-ext-num { font-size: 3rem; font-weight: 300; line-height: 1.1;
                          letter-spacing: -.03em; margin: .3rem 0 .1rem; }
        .inicio-ext-alto { color: var(--gti-propio); }
        .inicio-ext-bajo { color: var(--bs-body-color); }
        .inicio-ext-pais { font-size: 1.15rem; font-weight: 600; }
        .inicio-ext-glosa { font-size: .92rem; color: var(--gti-muted); margin-top: .35rem;
                            max-width: 28ch; }

        .inicio-cifras { display: flex; gap: 3rem; flex-wrap: wrap; margin-bottom: 1.8rem; }
        .inicio-cifra-num { font-size: 2.1rem; font-weight: 300; letter-spacing: -.02em; }
        .inicio-cifra-et { font-size: .72rem; font-weight: 700; letter-spacing: .1em;
                           text-transform: uppercase; color: var(--gti-muted); }

        .inicio-puertas { display: flex; gap: 1rem; flex-wrap: wrap; margin-top: .5rem; }
        .inicio-puerta { flex: 1 1 18rem; text-align: left; padding: 1.3rem 1.5rem;
                         border-radius: 6px; cursor: pointer; transition: all .15s;
                         border: 1px solid var(--bs-border-color);
                         background: var(--bs-body-bg); color: var(--bs-body-color); }
        .inicio-puerta:hover { transform: translateY(-2px);
                               box-shadow: 0 4px 14px rgba(0,0,0,.1); }
        .inicio-puerta-primaria { background: var(--gti-navy); color: #fff;
                                  border-color: var(--gti-navy); }
        .inicio-puerta-primaria .inicio-puerta-sub { color: rgba(255,255,255,.78); }
        /* `flex: 1 1 18rem` ya venia: con cuatro puertas se acomodan solas
           en 2x2 en una pantalla normal y en una columna en el telefono. */
        /* La implicancia: el hecho arriba, la lectura abajo. Se distingue
           con una guia a la izquierda y menos peso, no con otro color, para
           que no parezca una alerta. */
        /* La ficha del mercado elegido. Numeros grandes y en fila: la
           respuesta tiene que leerse sin buscarla. */
        .rango-aviso { font-size: .72rem; opacity: .7; margin-top: .3rem; }
        .rango-mal { color: var(--gti-malo, #B4352F); opacity: 1; font-weight: 500; }
        .fm-fila { display: flex; flex-wrap: wrap; gap: 1.1rem 2.2rem;
                   padding: .35rem 1rem .5rem; }
        .fm-dato { flex: 1 1 11rem; min-width: 10rem; }
        .rec-ficha { display: flex; gap: 1.2rem; align-items: center;
                     margin: .2rem 0 .8rem; }
        .rec-ficha .fm-fila { flex: 1; }
        .rec-tapa { width: 76px; border-radius: 4px; flex: 0 0 auto; }
        .fm-num { font-size: 1.62rem; font-weight: 600; line-height: 1.15;
                  color: var(--gti-principal); }
        .fm-rot { font-size: .7rem; letter-spacing: .055em; font-weight: 600;
                  text-transform: uppercase; color: var(--gti-muted);
                  margin-top: .12rem; }
        .fm-det { font-size: .76rem; line-height: 1.4; color: var(--gti-muted);
                  margin-top: .22rem; }
        .fm-pie { font-size: .68rem; opacity: .55; padding: 0 1rem .7rem; }
        .vineta-implica { font-size: .82rem; line-height: 1.45; margin: .15rem 0 .1rem;
                          padding-left: .62rem; border-left: 2px solid var(--gti-borde,
                          rgba(128,128,128,.32)); color: var(--gti-muted); }
        .inicio-puerta-marca { width: 1.65rem; height: 1.65rem; margin-bottom: .55rem;
                               opacity: .72; }
        .inicio-puerta-marca svg { width: 100%; height: 100%; display: block; }
        .inicio-puerta:hover .inicio-puerta-marca { opacity: 1; }
        .inicio-puerta-tit { font-size: 1.12rem; font-weight: 600; margin-bottom: .3rem; }
        .inicio-puerta-sub { font-size: .9rem; line-height: 1.45; color: var(--gti-muted); }

        /* Antes era un ícono mudo con tooltip. Alberto entró, salió y
         * reportó que no había forma de volver — el botón estaba ahí. Un
         * ícono sin texto no es una salida que alguien encuentre. */

        @media (max-width: 680px) {
          .inicio-titulo { font-size: 2.3rem; }
          .inicio-bajada { font-size: 1.15rem; }
          .inicio-regla { display: none; }
        }

        .lam-caja { display: flex; flex-direction: column;
                    padding-top: .9rem; background: var(--bs-body-bg);
                    border-top: 3px solid var(--gti-rojo); }
        /* A pantalla completa la caja es la pagina: sin esto queda una franja
           del alto que tenia dentro del tablero, centrada en negro. */
        .lam-caja:fullscreen { padding: 2.5rem 3.5rem; min-height: 100vh;
                               justify-content: center; }
        .lam-cuerpo { flex: 1 1 auto; display: flex; flex-direction: column;
                      min-height: 0; }
        /* 68ch se median en la letra del cuerpo, no en la del titular, que es
           el doble: usaba media lamina y partia la frase en cinco renglones. */
        .lam-texto { max-width: none; }
        .lam-rotulo { font-size: var(--lam-rotulo); font-weight: 700;
                      letter-spacing: var(--lam-rotulo-tr);
                      text-transform: uppercase; color: var(--gti-muted);
                      margin-bottom: .5rem; }
        .lam-titular { font-size: var(--lam-titular);
                       font-weight: var(--lam-titular-peso);
                       line-height: var(--lam-titular-lh);
                       letter-spacing: var(--lam-titular-tr);
                       max-width: 62ch; margin-bottom: .9rem;
                       text-wrap: balance; }
        .lam-caja:fullscreen .lam-titular { font-size: 2.7rem; }
        .lam-figura { flex: 0 0 auto; min-height: 0; margin-bottom: .5rem; }
        .lam-abajo { flex: 0 0 auto; }
        .lam-pie { font-size: var(--lam-pie); line-height: var(--lam-pie-lh);
                   max-width: 86ch;
                   color: var(--bs-body-color); opacity: .82;
                   border-left: 3px solid var(--gti-acento);
                   padding-left: .9rem; }
        .lam-caja:fullscreen .lam-pie { font-size: 1.15rem; }
        .lam-puntos { font-size: var(--lam-puntos); line-height: var(--lam-pie-lh);
                      max-width: 80ch;
                      margin: 1.2rem 0 1.6rem; padding-left: 1.3rem; }
        .lam-puntos li { margin-bottom: .95rem; }
        .lam-puntos li::marker { color: var(--gti-acento); font-weight: 700; }
        .lam-caja:fullscreen .lam-puntos { font-size: 1.45rem; }

        /* --- Progreso y navegacion ---------------------------------------- */
        .lam-progreso { margin: .1rem 0 1.1rem; }
        .lam-puntos-fila { display: flex; gap: .4rem; }
        .lam-punto { width: 26px; height: 3px; border-radius: 2px;
                     background: var(--bs-border-color); display: block;
                     transition: background .15s ease; }
        .lam-punto.es-actual { background: var(--gti-principal); }
        .lam-barra { display: flex; align-items: center; gap: .5rem;
                     padding: .9rem 0 .3rem; }
        /* El ancho fijo es sólo para los botones de ícono. Aplicado a
         * todos, aplastaba el de Descargar, que lleva texto: el ícono
         * quedaba encima de la palabra y la lupa se le superponía. */
        .lam-barra .btn { border: 1px solid var(--bs-border-color);
                          background: transparent; color: var(--bs-body-color); }
        .lam-anterior, .lam-siguiente { width: 2.2rem; }
        /* El boton de pantalla completa dejo de ser un icono mudo y ahora
           lleva rotulo, asi que no puede seguir midiendo 2,2rem: partia
           "Full screen" en dos lineas y se salia de su propia caja. */
        .lam-pantalla { white-space: nowrap; display: inline-flex;
                        align-items: center; gap: .4rem; }
        .lam-bajar { white-space: nowrap; display: inline-flex;
                     align-items: center; gap: .4rem; }
        .lam-barra .btn:hover { border-color: var(--gti-principal);
                                color: var(--gti-principal); }
        .lam-pantalla { margin-left: auto; }
        .lam-contador { font-size: .78rem; color: var(--gti-muted);
                        font-variant-numeric: tabular-nums; min-width: 3.4rem;
                        text-align: center; }
        /* Plotly dibuja su barra de herramientas al pasar el mouse: en una
           presentacion compartida es ruido sobre el grafico. */
        .lam-figura .modebar { display: none !important; }


        /* --- Fichas de título: la tapa y su número ------------------------
         * Un título es un nombre hasta que se le ve la tapa. "Moria ×20,7"
         * es un dato; la tapa al lado de la de Stranger Things es un
         * argumento. */
        .lam-fichas { display: flex; gap: 2rem; flex-wrap: wrap;
                      margin: 0 0 1.1rem; }
        .lam-ficha { display: flex; gap: .85rem; align-items: center; }
        .lam-tapa { width: var(--lam-tapa-w); height: var(--lam-tapa-h);
                    object-fit: cover;
                    border-radius: 4px; border: 1px solid var(--bs-border-color);
                    background: var(--bs-secondary-bg); }
        .lam-tapa-vacia { display: flex; align-items: center;
                          justify-content: center; padding: 6px;
                          font-size: .6rem; text-align: center;
                          color: var(--gti-muted); }
        .lam-ficha-dato { font-size: var(--lam-ficha-dato); font-weight: 600;
                          line-height: 1.1;
                          font-variant-numeric: tabular-nums; }
        .lam-ficha-titulo { font-size: .9rem; font-weight: 600; }
        .lam-ficha-etiqueta { font-size: .75rem; color: var(--gti-muted); }

        /* --- El membrete al pie de CADA lámina ----------------------------
         * Una lámina se saca por pantalla y viaja sola. Sin esto, la lámina
         * 4 llega a un mail sin decir de quién es ni que es un borrador. */
        .lam-membrete { display: flex; align-items: center; gap: .7rem;
                        margin-top: 1.4rem; padding-top: .65rem;
                        border-top: 1px solid var(--bs-border-color);
                        font-size: var(--lam-membrete); color: var(--gti-muted); }
        .lam-firma { font-weight: 600; color: var(--bs-body-color); }
        .lam-periodo { margin-left: auto; font-variant-numeric: tabular-nums; }
        .lam-barra-der { margin-left: auto; display: flex; gap: .5rem; }
        .lam-bajar { border: 1px solid var(--bs-border-color) !important;
                     background: transparent !important;
                     color: var(--bs-body-color) !important;
                     font-size: .78rem; }
        .lam-bajar:hover { border-color: var(--gti-principal) !important;
                           color: var(--gti-principal) !important; }
        .lam-caja:fullscreen .lam-membrete { font-size: .85rem; }
        .lam-caja:fullscreen .lam-ficha-dato { font-size: 2rem; }
        .lam-caja:fullscreen .lam-tapa { width: 96px; height: 144px; }
        @media (max-width: 767px) {
          .lam-fichas { gap: 1rem; }
          .lam-fuente { display: none; }
        }
        @media (max-width: 767px) {
          .lam-titular { font-size: 1.4rem; }
          .lam-puntos { font-size: 1rem; }
          .banda-conmutar { margin-left: 0; margin-top: .6rem; }
        }

        /* --- El tablero en un celular ------------------------------------- */
        /* Encabezado, filtros y tarjetas apilados de a uno sumaban mas de dos
           pantallas antes del primer grafico. De a dos por renglon. */
        @media (max-width: 575px) {
          .kpi-valor { font-size: 1.25rem; }
          .bslib-grid.kpi-fila { grid-template-columns: 1fr 1fr !important;
                                 height: auto !important; }
          .kpi-card .value-box-area { padding: .3rem .3rem; }
          .kpi-card .value-box-showcase { display: none !important; }
          .kpi-card .value-box-grid { grid-template-columns: 1fr !important;
                                      grid-template-rows: auto !important; }
          .kpi-card .value-box-area { justify-content: flex-start !important; }
          .banda-sub { display: none; }
          .banda-fila { gap: .7rem; }
          .banda-conmutar { margin-top: 0; flex: 1 1 40%; }
          .banda-dato:first-child { display: none; }
          .barra-controles { display: grid; grid-template-columns: 1fr 1fr;
                             gap: .6rem; }
          .barra-controles > .shiny-input-container,
          .barra-controles > .form-group { width: 100% !important; min-width: 0; }
          .barra-controles > :last-child,
          .barra-controles > .shiny-panel-conditional { grid-column: 1 / -1; }
        }
"""

# Bootstrap se arma **desde el tema**, no al lado del tema. Antes esta tabla
# repetía los colores a mano y la tipografía como string, así que la interfaz
# y los gráficos mostraban dos azules distintos y dos stacks de fuente que
# alguien iba a desincronizar. Si un token cambia en theme.py, cambia acá.
_DEFAULTS_CSS = {
    "body-bg": CLARO["page"],
    "body-color": CLARO["ink"],
    "border-radius": "0.55rem",
    "card-border-color": CLARO["borde"],
    "font-family-sans-serif": FUENTE,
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

_JS_REVELAR = """
// Aparición al entrar en pantalla. Se engancha a lo que Shiny inserta
// después, porque la portada se dibuja con render.ui y los bloques no
// existen cuando corre esto.
(function () {
  var visto = new WeakSet();
  function mirar() {
    var obs = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add("visible");
          obs.unobserve(e.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    document.querySelectorAll(".revelar").forEach(function (el) {
      if (visto.has(el)) return;
      visto.add(el);
      obs.observe(el);
    });
  }
  document.addEventListener("DOMContentLoaded", mirar);
  // Shiny redibuja la portada en cada cambio de idioma o de filtro.
  new MutationObserver(function () { mirar(); })
    .observe(document.body, { childList: true, subtree: true });
})();
"""

_JS_TEMA = """
// Traduce los filtros sin tocar lo elegido: cambia el texto de las opciones y
// su orden, nunca el valor, y no avisa ningún cambio al servidor.
Shiny.addCustomMessageHandler('retraducir-filtros', function(filtros) {
  filtros.forEach(function(f) {
    var el = document.getElementById(f.id);
    if (!el) return;
    var rotulo = document.getElementById(f.id + '-label');
    if (rotulo && f.rotulo) rotulo.textContent = f.rotulo;
    if (el.selectize) {
      var s = el.selectize, texto = s.settings.labelField;
      f.opciones.forEach(function(o, i) {
        if (!s.options[o[0]]) return;
        var nueva = Object.assign({}, s.options[o[0]], {$order: i + 1});
        nueva[texto] = o[1];
        s.updateOption(o[0], nueva);
      });
      if (f.ayuda) { s.settings.placeholder = f.ayuda; s.updatePlaceholder(); }
      return;
    }
    var elegido = el.value;
    f.opciones.forEach(function(o) {
      var op = Array.prototype.find.call(el.options, function(x) {
        return x.value === o[0];
      });
      if (op) { op.textContent = o[1]; el.appendChild(op); }
    });
    el.value = elegido;
  });
});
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


def _sello_draft(lg: str = "es"):
    """Membrete: chapa de borrador. Vacía `GTI_MARCA_AGUA` lo saca.

    **Esto revierte la decisión del CRO del Round 2**, que había sacado el
    nombre propio: "si esto se muestra a un cliente, «ALBERTO FRANCO PRUSZA»
    no va; en pantalla compartida se lee como una marca de agua rara".

    Razonaba sobre un entregable a cliente, y esto no es eso: es una pieza de
    portafolio, donde al que evalúan es al autor. Un trabajo sin firma en una
    búsqueda laboral no es discreto, es anónimo. Alberto lo pidió explícito el
    2026-12-16 y la decisión es suya.

    La chapa de BORRADOR se queda igual: avisa que los datos son una muestra
    y no una entrega, que es para lo que está.

    Desde el 2026-12-31 el nombre va en la franja de arriba, que está en todas
    las vistas y también en el celular, y ahí además lleva a su página.
    """
    if not config.MARCA_AGUA:
        return None
    return ui.div(
        ui.span(t("sello_borrador", lg), class_="sello-chapa"),
        class_="membrete",
    )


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
# Columnas que se repiten muchísimo: 530.800 filas para 94 países y 2
# categorías. Guardadas como texto, cada fila paga el string entero.
_REPETIDAS = ("pais", "pais_iso2", "categoria", "titulo", "temporada", "clave")

# El ETL la guarda por completitud, pero la app no la mira ni una vez.
_SIN_USO_EN_LA_APP = ("temporada",)


def _aliviar(df: pd.DataFrame) -> pd.DataFrame:
    """Baja la memoria del dataframe sin cambiar un solo dato.

    El tablero publicado se moría sola: arrancaba, se dejaba ver, y después
    dejaba de responder. No es un fallo de arranque —si no hubiera arrancado
    no se habría visto nunca— sino memoria que sube con el uso hasta que la
    instancia se cae. El ranking crudo son 68 MB en RAM, y cada filtro
    reactivo saca su copia.

    Dos cosas, las dos sin pérdida:

    - Se tira `temporada`, que el ETL guarda por completitud y la app no usa
      en ningún lado. Son 10,6 MB de peso muerto.
    - Las columnas que se repiten pasan a `category`: 94 países y 2
      categorías ocupaban 14 MB de texto repetido 530.800 veces.

    Medido: 68,0 MB -> 12,6 MB, un 81% menos. Los valores son idénticos;
    `category` cambia cómo se guardan, no qué dicen.
    """
    if df.empty:
        return df
    df = df.drop(columns=[c for c in _SIN_USO_EN_LA_APP if c in df.columns])
    for col in _REPETIDAS:
        if col in df.columns and not isinstance(df[col].dtype, pd.CategoricalDtype):
            df[col] = df[col].astype("category")
    return df


def _leer():
    """Carga los parquets. Devuelve DataFrames vacíos si todavía no hay ETL.

    Antes de leer nada intenta traer el dato publicado aparte (ver
    `src/datos_remotos.py`). Si no hay link, si la red falla o si el paquete no
    pasa los controles, lee el del bundle y lo dice: el tablero prefiere un
    dato viejo y declarado antes que uno nuevo y sin verificar.
    """
    vacio = pd.DataFrame()
    rutas, origen = datos_remotos.preparar()
    try:
        ranking = _aliviar(pd.read_parquet(rutas["ranking_paises.parquet"]))
        glob = _aliviar(pd.read_parquet(rutas["ranking_global.parquet"]))
        titulos = _aliviar(pd.read_parquet(rutas["titulos.parquet"]))
    except (FileNotFoundError, OSError) as exc:
        log.warning("No hay datos procesados (%s). Corré: python -m src.etl.pipeline", exc)
        return vacio, vacio, vacio, {}, origen
    man = {}
    manifest = rutas["manifest.json"]
    if manifest.exists():
        try:
            man = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            # Un manifest corrupto no puede tumbar la app: los parquets están
            # bien y el tablero se puede dibujar sin la ficha de trazabilidad.
            log.warning("manifest.json ilegible; se sigue sin él")
    return ranking, glob, titulos, man, origen


RANKING, GLOBAL, TITULOS, MANIFEST, ORIGEN_DATO = _leer()
# Queda en el log del servidor: en producción es el único lugar donde se puede
# ver por qué el tablero está mostrando el dato que muestra.
log.info("Origen del dato: %s (%s)", ORIGEN_DATO.fuente, ORIGEN_DATO.motivo)
SEMANAS = sorted(RANKING["semana"].unique()) if not RANKING.empty else []
PAISES = sorted(RANKING["pais"].unique()) if not RANKING.empty else []


# --------------------------------------------------------------------------- #
# UI
# --------------------------------------------------------------------------- #
# Períodos en lenguaje llano, no un deslizador de 4 a 285.
#
# El Key Account Manager fue directo: "«Semanas / Weeks», un deslizador de 4 a
# 285 — eso es la cocina". Nadie en una reunión piensa "quiero 52 semanas":
# piensa "el último año". Los valores son los mismos; lo que cambia es que el
# control ahora habla el idioma de quien decide.
PERIODOS = {
    "4": ("Último mes", "Last month"),
    "13": ("Último trimestre", "Last quarter"),
    "26": ("Últimos 6 meses", "Last 6 months"),
    "52": ("Último año", "Last year"),
    "0": ("Toda la serie", "Full history"),
    # Las ventanas de arriba cuelgan siempre de la última semana publicada.
    # Ésta no: deja elegir las dos puntas, que es lo que hace falta para
    # mirar un trimestre concreto o el mismo mes del año pasado.
    "custom": ("Entre dos fechas…", "Between two dates…"),
}

PRIMERA_SEMANA = SEMANAS[0] if SEMANAS else None
ULTIMA_SEMANA = SEMANAS[-1] if SEMANAS else None

# El mercado en foco. El Round 4 lo pidió por su cuenta —dos de los seis
# panelistas, sin conocer el Round 3— y es lo que vuelve contestable la
# afinidad: "qué rinde acá" no significa nada sin un "acá".
MERCADO_POR_DEFECTO = os.getenv("GTI_MERCADO") or "Argentina"
if MERCADO_POR_DEFECTO not in PAISES:
    MERCADO_POR_DEFECTO = PAISES[0] if PAISES else ""

def app_ui(request):
    """La página, en el idioma con el que venía la persona.

    El tablero es una sección del sitio de Alberto y los enlaces entre uno y
    otro llevan `?lang=`. Se resuelve acá, al armar la página, y no con un
    `update_select` desde el servidor: eso la mostraría primero en inglés y
    recalcularía todos los gráficos. Sin `?lang=` abre en inglés, como pidió
    Alberto el 2026-12-17.
    """
    pedido = request.query_params.get("lang")
    idioma = pedido if pedido in IDIOMAS else "en"
    return ui.page_sidebar(
        # La barra lateral deja de ser el tablero de control y pasa a ser el
        # cajón de herramientas: nace cerrada y sólo tiene lo que nadie necesita
        # tocar delante de un cliente.
        ui.sidebar(
            # Inglés y oscuro por defecto, pedido de Alberto el 2026-12-17.
            # El default lo fija la portada, que es la puerta de entrada, y el
            # tema es global (`data-bs-theme` en :root): dejar la portada oscura
            # y el tablero claro haría un destello al cambiar de vista. Así que
            # el default es de toda la app. El switch sigue estando.
            ui.input_select("lang", _bilingue("idioma"), choices=IDIOMAS, selected=idioma),
            ui.input_switch("oscuro", _bilingue("modo_oscuro"), value=True),
            ui.hr(),
            # El botón existe sólo donde el ETL puede correr. En el servidor
            # publicado no está, y el sello de "datos al …" de la banda sigue
            # diciendo de cuándo es el dato, que es lo que el visitante necesita.
            (
                ui.input_task_button(
                    "refrescar", _bilingue("actualizar"),
                    icon=icon_svg("rotate", height="0.8em"),
                )
                if config.ETL_EN_VIVO else None
            ),
            ui.output_ui("pie_sidebar"),
            width=250,
            open="closed",
            title=_bilingue("ajustes"),
        ),
        ui.tags.script(_JS_TEMA),
        ui.tags.script(_JS_REVELAR),
        # Round 2 — "Pieza ejecutiva". La banda es lo primero que ve el cliente
        # cuando se comparte la pantalla: marca, período y la frase de la semana.
        ui.output_ui("banda"),
        # Los filtros son estáticos y el servidor les retraduce la etiqueta cuando
        # cambia el idioma (`ui.update_select(label=...)`). Si se armaran dentro de
        # un `render.ui` quedarían bilingües o, peor, se volverían a crear en cada
        # cambio de idioma y perderían lo que el usuario había elegido.
        ui.div(
            ui.div(
                ui.input_select(
                    "pais_foco", "Mi mercado",
                    choices=PAISES, selected=MERCADO_POR_DEFECTO, width="13rem",
                ),
                ui.input_select(
                    "ventana", "Período",
                    choices={k: v[0] for k, v in PERIODOS.items()},
                    selected="52",
                ),
                # Aparece sólo con "Entre dos fechas". Ocupar lugar con un
                # control que no hace nada es peor que no tenerlo.
                ui.panel_conditional(
                    "input.ventana === 'custom'",
                    ui.input_date_range(
                        "rango", "",
                        start=(PRIMERA_SEMANA if ULTIMA_SEMANA is None
                               else max(PRIMERA_SEMANA,
                                        ULTIMA_SEMANA - pd.Timedelta(weeks=52))),
                        end=ULTIMA_SEMANA,
                        min=PRIMERA_SEMANA, max=ULTIMA_SEMANA,
                        format="dd/mm/yyyy", separator=" – ", width="100%",
                    ),
                    ui.output_ui("aviso_rango"),
                ),
                ui.input_select(
                    "categorias_sel", "Contenido",
                    choices={"ambos": "Películas y series", "Films": "Sólo películas",
                             "TV": "Sólo series"},
                    selected="ambos",
                ),
                ui.input_select(
                    "grupo", "Mercados",
                    choices={"todos": "Todos los países", "hispano": "Habla hispana",
                             "latam": "LATAM", "g7": "G7", "asia": "Asia-Pacífico"},
                    selected="todos",
                ),
                ui.input_selectize(
                    "paises", "",
                    choices=PAISES, multiple=True,
                    options={"placeholder": "Agregar un país…"},
                    # Dieciocho países de LATAM en 22rem eran cinco renglones.
                    width="min(100%, 48rem)",
                ),
                class_="barra-controles",
            ),
            ui.output_ui("fuentes"),
            class_="barra",
        ),
        # Dos vistas del mismo dato, en un navset **oculto**: Shiny suspende los
        # outputs del panel que no se ve, así que entrar a la presentación no
        # obliga a calcular los diez gráficos del tablero, ni al revés. Con
        # `panel_conditional` se calcularían los dos juegos siempre.
        ui.navset_hidden(
            # La portada va PRIMERA y es la que se abre. Hasta ahora el que
            # entraba caía en el tablero: una grilla densa y un número llamado
            # "gusto propio promedio" que no dice nada solo. Quien abre el link
            # sin saber qué es esto tiene que poder entenderlo antes de juzgarlo.
            ui.nav_panel("", inicio_ui("inicio"), value="inicio"),
            ui.nav_panel("", modelo_ui("modelo"), value="modelo"),
            ui.nav_panel("", trivia_ui("trivia"), value="trivia"),
            ui.nav_panel(
                "",
                kpis_ui("kpis"),
                # Los gráficos primero. Había que bajar dos pantallas —cuatro en un
                # celular— para ver el primero de un tablero. La frase de la semana
                # ya está en la banda; el resumen y las agujas vienen después de
                # lo que resumen.
                ui.output_ui("actos"),
                narrativa_ui("narrativa"),
                ui.card(
                    ui.card_header(ui.output_text("titulo_medidores")),
                    ui.layout_column_wrap(
                        output_widget("med_gusto", height="190px"),
                        output_widget("med_alcance", height="190px"),
                        output_widget("med_rotacion", height="190px"),
                        output_widget("med_cobertura", height="190px"),
                        width="15rem",
                        gap="0.5rem",
                        heights_equal="row",
                    ),
                    ui.div(ui.output_text("pie_medidores"), class_="medidores-pie"),
                    class_="medidores-card mt-3",
                ),
                value="tablero",
            ),
            ui.nav_panel("", laminas_ui("laminas"), value="presentacion"),
            id="vista",
        ),
        # La misma franja que lleva la cocina, en el renglón de arriba de todo.
        # Ahí estaba el nombre del tablero, que la portada y la banda ya dicen.
        title=ui.output_ui("franja"),
        window_title=f"{t('app_titulo', idioma)} · {theme.AUTOR}",
        theme=TEMA,
        fillable=False,
    )


# --------------------------------------------------------------------------- #
# Servidor
# --------------------------------------------------------------------------- #
def _armar_tabla_titulos(df, lg, limite=None, crudo=False):
    """Las columnas de la tabla de títulos, para la pantalla y para el CSV.

    Vive fuera del `@render` porque si cada uno armara lo suyo, el archivo
    que alguien baja y la tabla que acaba de mirar podrían no coincidir, y
    nadie se enteraría hasta que alguien los comparara en una reunión.

    Los números son números en las dos: como texto, "9,8 M" ordenaba después
    de "77,5 M" y el filtro de la columna no servía. En pantalla las horas van
    en millones, para que se lean; en la planilla (`crudo=True`), enteras.
    """
    vista = df.sort_values("semanas", ascending=False)
    if limite:
        vista = vista.head(limite)

    def pct(v):
        if pd.isna(v):
            return None
        # En el archivo van cuatro decimales, no uno como en pantalla ni los
        # dieciséis del float. El alcance es países sobre total: con 93
        # países lo más fino que puede distinguir es 1/93 = 1,08%, así que
        # «1,0752688172043012» no es precisión, es ruido de representación.
        # Cuatro decimales quedan muy por debajo de esa resolución y dejan
        # la celda legible.
        return round(float(v) * 100, 4 if crudo else 1)

    salida = pd.DataFrame({
        t("eje_titulo", lg): vista["titulo"],
        t("eje_categoria", lg): [categoria_label(c, lg) for c in vista["categoria"]],
        t("eje_semanas", lg): vista["semanas"],
        t("eje_paises", lg): vista["paises"],
        t("eje_puesto", lg): vista["mejor_puesto"],
        t("eje_alcance_pico", lg): [pct(v) for v in vista["alcance"]],
    })
    if "horas_vistas" in vista.columns:
        if crudo:
            # `Int64` y no float: con huecos, una columna de enteros se vuelve
            # float y sale «221800000,0». Las horas vistas no tienen decimales,
            # y ese «,0» en cada celda es ruido en la planilla de alguien.
            salida[t("eje_horas", lg)] = pd.array(
                [None if pd.isna(v) else int(v) for v in vista["horas_vistas"]],
                dtype="Int64")
        else:
            salida[t("eje_horas_millones", lg)] = [
                None if pd.isna(v) else round(float(v) / 1e6, 1)
                for v in vista["horas_vistas"]
            ]
    if "genero_principal" in vista.columns:
        salida[t("eje_genero", lg)] = [
            genero_label(g, lg) if pd.notna(g) else ("" if crudo else "—")
            for g in vista["genero_principal"]
        ]
    if "anio" in vista.columns:
        # Un año escrito «2025,0» delata que la columna se volvió float por
        # tener huecos. `Int64` admite el hueco sin dejar de ser entero. La
        # grilla de la pantalla es al revés: escribe el hueco como "<NA>", y a
        # un float sin decimales lo muestra entero.
        anios = [int(a) if pd.notna(a) else None for a in vista["anio"]]
        salida[t("eje_anio", lg)] = (
            pd.array(anios, dtype="Int64") if crudo
            else pd.Series(anios, index=vista.index, dtype="float64"))
    return salida


def _nombres_de_paises(lang: str) -> dict[str, str]:
    """país como viene en los datos → como se lee, en el orden de lectura."""
    return dict(sorted(((p, pais_label(p, lang)) for p in PAISES),
                       key=lambda par: _sin_tilde(par[1])))


def _sin_tilde(texto: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if not unicodedata.combining(c)).lower()


def server(input, output, session):
    @reactive.calc
    def lang() -> str:
        return input.lang() or "es"

    @reactive.calc
    def tk() -> dict:
        return tema(bool(input.oscuro()))

    @render.ui
    def franja():
        lg = lang()
        # La dirección completa y no "./": shinyapps.io agrega un <base> con
        # la de su servidor interno y un enlace relativo llevaría ahí.
        inicio = (session.clientdata.url_pathname() if config.HAY_INICIO
                  else config.SITIO_INICIO_GITHUB)
        cocina = (f"{inicio}?ver=cocina&" if config.HAY_COCINA
                  else f"{config.SITIO_COCINA}?")
        return ui.tags.nav(
            ui.a(ui.tags.b(f"← {theme.AUTOR}"),
                 ui.span(t("franja_inicio", lg)),
                 href=f"{inicio}?lang={lg}"),
            ui.a(ui.span(t("franja_otro", lg)), " ",
                 t("franja_cocina", lg), " →",
                 href=f"{cocina}lang={lg}"),
            class_="franja", aria_label=theme.AUTOR,
        )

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
    def ventana_semanas() -> int:
        """Cuántas semanas pide el período elegido. 0 significa toda la serie."""
        elegido = input.ventana() or "52"
        if elegido == "custom":
            # El largo lo define el rango, no un número fijo. Se mide acá
            # para que el período anterior siga siendo "otro tanto".
            return len(semanas_filtro())
        pedido = int(elegido)
        return len(SEMANAS) if pedido == 0 else min(pedido, len(SEMANAS))

    @reactive.calc
    def semanas_filtro() -> list:
        """Las semanas que quedan dentro del período elegido.

        Con "Entre dos fechas" el recorte es por fecha y no por cantidad: se
        toman las semanas cuyo cierre cae dentro del rango. Si el rango no
        contiene ninguna —se puede elegir una semana al medio de dos— se
        devuelve vacío y el tablero avisa, en vez de mostrar el último año
        como si nada hubiera cambiado.
        """
        if not SEMANAS:
            return []
        if (input.ventana() or "") != "custom":
            return SEMANAS[-ventana_semanas():]
        rango = input.rango()
        if not rango or len(rango) != 2 or not rango[0] or not rango[1]:
            return SEMANAS[-52:]
        desde, hasta = (pd.Timestamp(rango[0]), pd.Timestamp(rango[1]))
        if desde > hasta:
            desde, hasta = hasta, desde
        return [s for s in SEMANAS if desde <= pd.Timestamp(s) <= hasta]

    @reactive.calc
    def categorias_filtro() -> list[str]:
        """El selector de uno se traduce a la lista que esperan los filtros.

        Tres casillas de verificación son tres decisiones; un selector con
        "Películas y series / Sólo películas / Sólo series" es una. Y no
        existe el estado sin sentido de las dos casillas desmarcadas, que
        vaciaba el tablero entero sin explicar por qué.
        """
        elegido = input.categorias_sel() or "ambos"
        return [] if elegido == "ambos" else [elegido]

    @reactive.calc
    def ranking_filtrado() -> pd.DataFrame:
        ranking = datos()[0]
        if ranking.empty:
            return ranking
        df = ranking[ranking["semana"].isin(semanas_filtro())]
        cats = categorias_filtro()
        if cats:
            df = df[df["categoria"].isin(cats)]
        elegidos = list(input.paises() or [])
        if elegidos:
            df = df[df["pais"].isin(elegidos)]
        return df

    @reactive.calc
    def ranking_previo_sin_filtro_pais() -> pd.DataFrame:
        """La misma cantidad de semanas, inmediatamente antes de la ventana.

        Es lo que hace comparable el delta de los KPIs. Si no hay suficientes
        semanas previas se devuelve vacío y las tarjetas lo dicen, en vez de
        comparar contra una ventana más corta y llamarlo variación.
        """
        ranking = datos()[0]
        if ranking.empty:
            return ranking
        n = ventana_semanas()
        if not n:
            return ranking.iloc[0:0]
        # Las n semanas inmediatamente ANTERIORES a la ventana elegida, no
        # las anteriores al final de la serie. Con "Entre dos fechas" en el
        # medio del histórico, lo segundo comparaba contra un bloque que no
        # tiene nada que ver, y los deltas de los KPIs quedaban mintiendo.
        actuales = semanas_filtro()
        if not actuales:
            return ranking.iloc[0:0]
        corte = SEMANAS.index(actuales[0])
        if corte < n:
            return ranking.iloc[0:0]
        sem = SEMANAS[corte - n:corte]
        df = ranking[ranking["semana"].isin(sem)]
        cats = categorias_filtro()
        if cats:
            df = df[df["categoria"].isin(cats)]
        return df

    @reactive.calc
    def ranking_previo() -> pd.DataFrame:
        """La ventana previa, con el filtro de mercados aplicado."""
        df = ranking_previo_sin_filtro_pais()
        elegidos = list(input.paises() or [])
        if elegidos and not df.empty:
            df = df[df["pais"].isin(elegidos)]
        return df

    @reactive.calc
    def global_filtrado() -> pd.DataFrame:
        glob = datos()[1]
        if glob.empty:
            return glob
        df = glob[glob["semana"].isin(semanas_filtro())]
        cats = categorias_filtro()
        if cats:
            df = df[df["tipo"].isin(cats)]
        return df

    # ----------------------------------------------------------------- #
    # Encabezado
    # ----------------------------------------------------------------- #
    # Las etiquetas de los filtros se retraducen en vez de volver a crearse.
    # Armarlas dentro de un `render.ui` las dejaría bilingües o, peor, las
    # recrearía en cada cambio de idioma perdiendo la selección del usuario.
    @reactive.effect(priority=10)
    @reactive.event(lang)
    async def _retraducir_filtros():
        """Traduce los textos, y sólo los textos.

        Con `ui.update_select` había que mandar también lo elegido, y Shiny
        entrega esos mensajes recién cuando terminó de calcular los gráficos:
        unos cinco segundos después. Si en ese rato alguien tocaba un filtro,
        el mensaje viejo se lo pisaba: elegías LATAM y volvía solo a "Todos".
        Un mensaje que no lleva la selección no puede pisarla.
        """
        lg = lang()

        def filtro(id_, rotulo, opciones, ayuda=""):
            return {"id": id_, "rotulo": rotulo, "ayuda": ayuda,
                    "opciones": [[k, v] for k, v in opciones.items()]}

        await session.send_custom_message("retraducir-filtros", [
            filtro("pais_foco", t("f_mercado", lg), _nombres_de_paises(lg)),
            filtro("ventana", t("barra_periodo", lg),
                   {k: v[0 if lg == "es" else 1] for k, v in PERIODOS.items()}),
            filtro("categorias_sel", t("barra_contenido", lg),
                   {"ambos": t("cat_ambos", lg), "Films": t("cat_solo_films", lg),
                    "TV": t("cat_solo_tv", lg)}),
            filtro("grupo", t("barra_mercados", lg),
                   {"todos": t("f_paises_todos", lg),
                    "hispano": t("grupo_hispano", lg), "latam": "LATAM",
                    "g7": "G7", "asia": t("grupo_asia", lg)}),
            filtro("paises", "", _nombres_de_paises(lg),
                   ayuda=t("f_paises_agregar", lg)),
        ])

    # Qué vista está arriba. Es un `reactive.value` y no `input.vista()`
    # porque el navset oculto no emite cambios cuando lo mueve el servidor:
    # leerlo devolvería siempre la primera pestaña.
    # Tres vistas, así que el estado es el nombre de la vista y no un
    # booleano: con "inicio" en el medio, `not en_presentacion()` ya no
    # alcanza para saber a dónde ir.
    vista = reactive.value("inicio")

    def _ir(donde: str):
        vista.set(donde)
        ui.update_navs("vista", selected=donde)

    # Lo que pide la portada. Lleva el contador del botón además del destino
    # para que dos clics seguidos a la misma puerta cuenten como dos eventos:
    # con el nombre solo, `reactive.event` no vería cambio y el segundo clic
    # no haría nada.
    destino_portada = reactive.value(None)
    idioma_portada = reactive.value(None)

    @reactive.effect
    @reactive.event(idioma_portada)
    def _cambiar_idioma_desde_la_portada():
        pedido = idioma_portada()
        if pedido:
            ui.update_select("lang", selected=pedido[0])

    @reactive.effect
    @reactive.event(destino_portada)
    def _ir_a_lo_que_pidio_la_portada():
        pedido = destino_portada()
        if pedido:
            _ir(pedido[0])

    # `laminas_server` se suspende cuando no está activa, y lo decide con
    # este booleano derivado.
    @reactive.calc
    def en_presentacion() -> bool:
        return vista() == "presentacion"

    @reactive.effect
    @reactive.event(input.conmutar)
    def _conmutar_vista():
        _ir("tablero" if vista() == "presentacion" else "presentacion")

    @reactive.effect
    @reactive.event(input.ir_inicio)
    def _volver_a_la_portada():
        _ir("inicio")

    @reactive.effect
    @reactive.event(input.ir_modelo)
    def _ver_el_modelo():
        _ir("modelo")

    @reactive.effect
    @reactive.event(input.ir_trivia)
    def _jugar():
        _ir("trivia")

    @render.ui
    def banda():
        """La banda de apertura: marca, período y la frase de la semana.

        El CRO lo dijo sin vueltas: "Toda esta pantalla está diciendo algo y
        nadie lo dice en una oración". La frase es eso — una sola línea, en
        tipografía de titular, armada con las cifras que ya están calculadas.
        """
        lg = lang()
        ranking = ranking_filtrado()
        sem = semanas_filtro()

        periodo = (
            f"{min(sem).strftime('%m/%Y')} – {max(sem).strftime('%m/%Y')}"
            if sem else "—"
        )
        meta = []
        if sem and not ranking.empty:
            meta = [
                (metrics.fmt_entero(ranking["pais"].nunique(), lg),
                 t("meta_paises", lg)),
                (metrics.fmt_entero(len(sem), lg), t("meta_semanas", lg)),
                # Dos fechas, no una. "Datos al" es la última semana medida;
                # el chip de la fuente dice cuándo Netflix la publicó, y son
                # unos diez días después. Verlas juntas sin distinguirlas
                # hacía pensar que el tablero estaba atrasado.
                (max(sem).strftime("%d/%m/%Y"),
                 f"{t('meta_datos_al', lg)} · {t('meta_cierre_semana', lg)}"),
            ]

        # La frase dice "el mundo": se calcula sobre el mundo, aunque el
        # filtro de mercados esté puesto. Con LATAM decía "7 de los 7 países
        # con datos, el 100% del mapa".
        mundo = ranking_sin_filtro_pais()
        lider = metrics.lider_de_la_semana(mundo) if not mundo.empty else None
        frase = (
            t("banda_frase", lg, titulo=lider["titulo"], paises=lider["paises"],
              total=lider["de"], pct=metrics.fmt_pct(lider["alcance"] * 100, 0, lg))
            if lider else t("sin_datos", lg)
        )

        return ui.div(
            ui.div(
                ui.div(
                    _LOGO,
                    ui.div(
                        ui.div(t("app_titulo", lg), class_="banda-titulo"),
                        # La linea que todo el mundo lee. Tiene dos
                        # trabajos y los dos importan:
                        #
                        # 1. Decir que es el indice. "Indice de Gusto
                        #    Global" arriba y "Gusto propio promedio" en un
                        #    KPI son dos nombres que nadie ata solo, y el
                        #    numero queda sin significado. Alberto pregunto
                        #    dos veces que queria decir; la respuesta va aca,
                        #    no en un tooltip.
                        # 2. No exagerar la fuente. Llevaba un inciso —"en
                        #    Netflix, no en todo lo que se ve"— que el pidio
                        #    sacar por pesado. Se saca el inciso, no el
                        #    "en Netflix": sin eso la frase dice "lo que mira
                        #    cada pais", que es mas de lo que el dato sabe.
                        # ui.HTML y no ui.div a secas: el subtítulo lleva
                        # un <b> en "gusto propio alto", que es justo la
                        # parte que hay que poder leer de un vistazo. Es
                        # texto nuestro de i18n, no entrada de nadie.
                        ui.div(
                            ui.HTML(t("banda_sub_honesta", lg)),
                            class_="banda-sub",
                        ),
                    ),
                    _sello_draft(lg),
                    class_="banda-marca",
                ),

                ui.div(
                    ui.div(ui.tags.b(periodo), ui.span(t("meta_periodo", lg)),
                           class_="banda-dato"),
                    *[ui.div(ui.tags.b(v), ui.span(k), class_="banda-dato")
                      for v, k in meta],
                    class_="banda-meta",
                ),
                # Volver a la portada. Sin esto se entra una vez y no se
                # puede releer qué era el índice: justo lo que la portada
                # viene a resolver.
                ui.input_action_button(
                    "ir_inicio",
                    t("volver_inicio", lg),
                    icon=icon_svg("house", height="0.75em"),
                    class_="btn btn-sm banda-conmutar",
                ),
                ui.input_action_button(
                    "ir_trivia",
                    t("ver_trivia", lg),
                    icon=icon_svg("circle-question", height="0.75em"),
                    class_="btn btn-sm banda-conmutar",
                ),
                ui.input_action_button(
                    "ir_modelo",
                    t("ver_modelo", lg),
                    icon=icon_svg("chart-line", height="0.75em"),
                    class_="btn btn-sm banda-conmutar",
                ),
                ui.input_action_button(
                    "conmutar",
                    t("ver_tablero" if en_presentacion() else "ver_presentacion", lg),
                    icon=icon_svg(
                        "table-columns" if en_presentacion() else "play",
                        height="0.75em",
                    ),
                    class_="btn btn-sm banda-conmutar",
                ),
                class_="banda-fila",
            ),
            ui.div(frase, class_="banda-frase"),
            class_="banda",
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
            ranking_filtrado(), global_filtrado(), ranking_previo(), lang(),
            mundo=ranking_sin_filtro_pais(),
            mundo_previo=ranking_previo_sin_filtro_pais(),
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
        idx = metrics.indice_gusto_local(ranking, ranking_sin_filtro_pais())
        gusto = float(idx["indice_local"].mean()) if not idx.empty else None

        previo = ranking_previo()
        idx_prev = (
            metrics.indice_gusto_local(previo, ranking_previo_sin_filtro_pais())
            if not previo.empty else None
        )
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
            ranking_filtrado(), global_filtrado(), datos()[2], lang(),
            mundo=ranking_sin_filtro_pais(),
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
        # Cambiar de idioma redibuja las pestañas: sin esto, volvía siempre a la
        # primera a quien estaba leyendo otra.
        with reactive.isolate():
            abierta = input.acto() if "acto" in input else None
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
                        output_widget("g_evolucion", height="480px"),
                        full_screen=True,
                    ),
                    ui.card(
                        ui.output_ui("cab_tipo"),
                        output_widget("g_tipo", height="480px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                ui.card(
                    _cabecera_grafico(t("g_cuota_local", lg),
                                      t("g_cuota_local_sub", lg)),
                    output_widget("g_cuota", height="440px"),
                    full_screen=True,
                ),
                value="gusto",
            ),
            # Todo lo que depende de "Mi mercado", junto. Estaba mezclado con lo
            # del mundo, y ocho gráficos en una pestaña tardaban doce segundos:
            # Shiny sólo calcula y dibuja lo de la pestaña que se mira.
            ui.nav_panel(
                _acto("tab_mercado"),
                ui.output_ui("ficha_mercado"),
                # De qué está hecho el Top 10 del mercado elegido: qué géneros
                # y de qué países.
                ui.layout_columns(
                    ui.card(
                        ui.output_ui("cab_generos"),
                        output_widget("g_generos", height="480px"),
                        full_screen=True,
                    ),
                    ui.card(
                        ui.output_ui("cab_origen"),
                        output_widget("g_origen", height="480px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                # Round 4: la unidad de análisis baja de país a título y sube
                # a bloque de mercados, que es como compra y programa quien
                # trabaja en esto.
                ui.layout_columns(
                    ui.card(
                        ui.output_ui("cab_afinidad"),
                        output_widget("g_afinidad", height="480px"),
                        full_screen=True,
                    ),
                    ui.card(
                        ui.output_ui("cab_gemelos"),
                        output_widget("g_gemelos", height="480px"),
                        full_screen=True,
                    ),
                    col_widths={"md": 12, "xl": 6},
                ),
                value="mercado",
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
                    _cabecera_grafico(t("g_curva_vida", lg),
                                      t("g_curva_vida_sub", lg)),
                    output_widget("g_curva_vida", height="340px"),
                    full_screen=True,
                ),
                ui.card(
                    _cabecera_grafico(t("g_buscador", lg), t("g_buscador_sub", lg)),
                    ui.output_ui("buscador"),
                    ui.output_ui("ficha_titulo"),
                    ui.output_ui("graficos_titulo"),
                ),
                ui.card(
                    ui.card_header(
                        ui.div(
                            ui.span(t("g_tabla_titulos", lg)),
                            ui.download_button(
                                "bajar_titulos", t("bajar_csv", lg),
                                icon=icon_svg("download", height="0.75em"),
                                class_="btn btn-sm btn-bajar-csv",
                            ),
                            class_="cabecera-con-boton",
                        )
                    ),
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
            selected=abierta,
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
        cats = categorias_filtro()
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
            destacados={mercado(), *(input.paises() or [])},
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
        # Qué países son "los de arriba" se decide acá, no en el gráfico: el
        # gráfico recibe la serie y no sabe de qué ranking salió. Con esa
        # pertenencia pinta cada línea con la familia de color que le toca.
        altos: set[str] = set()
        if not elegidos or len(elegidos) > 6:
            orden = metrics.ranking_paises_por_gusto(base)
            if elegidos:
                # Un grupo grande —LATAM son 18— es el mismo borrón: se
                # muestran sus extremos, y el mercado de quien mira.
                orden = orden[orden["pais"].isin(elegidos)]
            altos = set(orden.head(3)["pais"])
            muestra = list(altos) + orden.tail(3)["pais"].tolist()
            if mercado() in elegidos and mercado() not in muestra:
                muestra.append(mercado())
            elegidos = muestra
        return charts.evolucion_gusto(
            serie[serie["pais"].isin(elegidos)], tk(), lang(), grupo_alto=altos,
            foco=mercado(),
        )

    @render_plotly
    def g_cuota():
        ranking = ranking_filtrado()
        if ranking.empty:
            return charts.vacio(tk(), lang(), 380)
        return charts.cuota_local(metrics.cuota_local(ranking, datos()[2]), tk(), lang())

    # ----------------------------------------------------------------- #
    # Mesa de catálogo (round 4)
    #
    # Las tres se calculan sobre `ranking_sin_filtro_pais()`: el denominador
    # es el mundo entero. Una afinidad medida contra cinco países elegidos a
    # mano, o un solapamiento contra una lista filtrada, serían otro número
    # con el mismo nombre.
    # ----------------------------------------------------------------- #
    @reactive.calc
    def mercado() -> str:
        return input.pais_foco() or MERCADO_POR_DEFECTO

    @render.ui
    def cab_afinidad():
        lg = lang()
        base = ranking_sin_filtro_pais()
        return _cabecera_grafico(
            t("g_afinidad", lg),
            t("g_afinidad_sub", lg, pais=pais_label(mercado(), lg),
              paises=base["pais"].nunique() if not base.empty else 0),
        )

    @render.ui
    def cab_gemelos():
        lg = lang()
        return _cabecera_grafico(
            t("g_gemelos", lg),
            t("g_gemelos_sub", lg, pais=pais_label(mercado(), lg)),
        )

    @render_plotly
    def g_afinidad():
        base = ranking_sin_filtro_pais()
        if base.empty:
            return charts.vacio(tk(), lang(), 480)
        return charts.afinidad(
            metrics.afinidad_por_titulo(base, mercado()), tk(), lang()
        )

    @render_plotly
    def g_gemelos():
        base = ranking_sin_filtro_pais()
        if base.empty:
            return charts.vacio(tk(), lang(), 480)
        return charts.mercados_gemelos(
            metrics.mercados_gemelos(base, mercado()), tk(), lang()
        )

    # --- De qué está hecho el Top 10 de un mercado ----------------------- #
    @render.ui
    def cab_generos():
        lg = lang()
        return _cabecera_grafico(
            t("g_generos", lg, pais=pais_label(mercado(), lg)), t("g_generos_sub", lg))

    @render_plotly
    def g_generos():
        return charts.generos_del_mercado(
            metrics.generos_del_mercado(
                ranking_sin_filtro_pais(), datos()[2], mercado()),
            mercado(), tk(), lang(),
        )

    @render.ui
    def cab_origen():
        lg = lang()
        return _cabecera_grafico(
            t("g_origen", lg, pais=pais_label(mercado(), lg)), t("g_origen_sub", lg))

    @render_plotly
    def g_origen():
        return charts.origen_de_lo_visto(
            metrics.origen_de_lo_visto(
                ranking_sin_filtro_pais(), datos()[2], mercado()),
            tk(), lang(),
        )

    @reactive.calc
    def por_tipo() -> pd.DataFrame:
        return metrics.indice_por_tipo(ranking_sin_filtro_pais())

    @render.ui
    def cab_tipo():
        lg = lang()
        df = por_tipo()
        return _cabecera_grafico(
            t("g_tipo", lg),
            t("g_tipo_sub", lg, n=int((df["diferencia"] > 0).sum()), total=len(df))
            if len(df) else "",
        )

    @render_plotly
    def g_tipo():
        return charts.indice_por_tipo(por_tipo(), tk(), lang(), foco=mercado())

    # --- El buscador de títulos ------------------------------------------ #
    @reactive.calc
    def opciones_de_titulo() -> dict[str, str]:
        """«categoría|título» → lo que se lee en la lista, los conocidos primero."""
        titulos = datos()[2]
        if titulos.empty:
            return {}
        lg = lang()
        orden = titulos.sort_values("apariciones", ascending=False)
        return {
            f"{c}|{n}": f"{n} · {categoria_label(c, lg)}"
            for n, c in zip(orden["titulo"].astype(str), orden["categoria"].astype(str))
        }

    @render.ui
    def buscador():
        """El campo vacío; las opciones llegan después, desde el servidor.

        Son 12.885 títulos: escritos en la página pesan más que el resto del
        tablero junto. Con `server=True` el navegador pide sólo los que
        coinciden con lo que se escribe.
        """
        lg = lang()
        opciones = opciones_de_titulo()
        with reactive.isolate():
            try:
                elegido = input.titulo_buscado()
            except SilentException:
                elegido = None
            if elegido not in opciones:
                lider = metrics.lider_de_la_semana(datos()[0])
                elegido = next(
                    (k for k in opciones if lider and k.split("|", 1)[1] == lider["titulo"]),
                    None,
                )

        async def llenar():
            ui.update_selectize("titulo_buscado", choices=opciones,
                                selected=elegido, server=True)

        # Después de que la página dibuje el campo: antes no hay a quién
        # mandarle las opciones.
        session.on_flushed(llenar, once=True)
        return ui.input_selectize(
            "titulo_buscado", None, choices=[], width="100%",
            options={"placeholder": t("rec_elegir", lg)},
        )

    @reactive.calc
    def recorrido() -> dict | None:
        clave = input.titulo_buscado()
        if not clave or "|" not in clave:
            return None
        categoria, titulo = clave.split("|", 1)
        rec = metrics.recorrido_de_titulo(datos()[0], titulo, categoria, mercado())
        return {**rec, "titulo": titulo, "categoria": categoria} if rec else None

    @render.ui
    def ficha_titulo():
        rec = recorrido()
        if not rec:
            return None
        lg = lang()
        fecha = "%d/%m/%Y"
        pais = pais_label(mercado(), lg)
        titulos = datos()[2]
        fila = titulos[(titulos["titulo"] == rec["titulo"])
                       & (titulos["categoria"] == rec["categoria"])]
        # Por la fila y no por el nombre: hay películas y series homónimas.
        tapa = metrics.tapas_por_titulo(fila, lg).get(rec["titulo"])

        def dato(valor, detalle):
            return ui.div(ui.div(valor, class_="fm-num"),
                          ui.div(detalle, class_="fm-det"), class_="fm-dato")

        return ui.div(
            (ui.img(src=f"https://image.tmdb.org/t/p/w185{tapa}",
                    alt=rec["titulo"], class_="rec-tapa") if tapa else None),
            ui.div(
                dato(metrics.fmt_entero(rec["paises"], lg), t("rec_det_paises", lg)),
                dato(metrics.fmt_entero(rec["semanas"], lg),
                     t("rec_det_semanas", lg, desde=rec["desde"].strftime(fecha),
                       hasta=rec["hasta"].strftime(fecha))),
                dato(metrics.fmt_entero(rec["pico"], lg),
                     t("rec_det_pico", lg, cuando=rec["pico_semana"].strftime(fecha))),
                dato(metrics.fmt_entero(rec["paises_numero_uno"], lg),
                     t("rec_det_uno", lg)),
                dato(f"#{rec['mi_mejor']}" if rec["mi_mejor"] else "—",
                     t("rec_det_mio", lg, pais=pais, n=rec["mis_semanas"])
                     if rec["mi_mejor"] else t("rec_det_nunca", lg, pais=pais)),
                class_="fm-fila",
            ),
            class_="rec-ficha",
        )

    @render.ui
    def graficos_titulo():
        if not recorrido():
            return None
        return ui.layout_columns(
            output_widget("g_rec_semanal", height="340px"),
            output_widget("g_rec_mapa", height="340px"),
            col_widths={"md": 12, "xl": 6},
        )

    @render_plotly
    def g_rec_semanal():
        rec = recorrido()
        if not rec:
            return charts.vacio(tk(), lang(), 340)
        return charts.recorrido_semanal(rec, rec["categoria"], mercado(), tk(), lang())

    @render_plotly
    def g_rec_mapa():
        rec = recorrido()
        if not rec:
            return charts.vacio(tk(), lang(), 340)
        return charts.recorrido_en_el_mapa(rec, rec["categoria"], tk(), lang())

    @render_plotly
    def g_curva_vida():
        ranking = ranking_filtrado()
        if ranking.empty:
            return charts.vacio(tk(), lang(), 340)
        return charts.curva_de_vida(metrics.curva_de_vida(ranking), tk(), lang())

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

    @render.ui
    def aviso_rango():
        """Qué quedó dentro del rango, dicho en semanas.

        El selector habla en fechas y el tablero piensa en semanas: entre
        dos martes puede no haber ninguna. Sin esto, elegir un rango flaco
        deja todo vacío sin que nada diga por qué.
        """
        if (input.ventana() or "") != "custom":
            return None
        lg = lang()
        n = len(semanas_filtro())
        if not n:
            return ui.div(t("rango_vacio", lg), class_="rango-aviso rango-mal")
        return ui.div(t("rango_ok", lg, n=n), class_="rango-aviso")

    @render.ui
    def ficha_mercado():
        """Dónde cae el mercado elegido, dicho en números y no en un gráfico.

        El Round 3 lo pidió así: *"si mi cliente está en el medio,
        desaparece"*. El ranking de al lado dibuja las puntas; esto contesta
        por el país que eligió quien mira, esté donde esté.
        """
        lg = lang()
        pais = mercado()
        if not pais:
            return None
        # Contra todos los países, aunque haya un filtro de mercados: el
        # puesto es entre 93, y el gemelo se busca en el mundo.
        f = metrics.ficha_mercado(ranking_sin_filtro_pais(), datos()[2], pais)
        if not f:
            return None

        def dato(valor, rotulo, detalle=None):
            return ui.div(
                ui.div(valor, class_="fm-num"),
                ui.div(rotulo, class_="fm-rot"),
                (ui.div(detalle, class_="fm-det") if detalle else None),
                class_="fm-dato",
            )

        # Dónde cae respecto de la mediana, que es la comparación que se
        # entiende sin explicar: la mitad de los países está de cada lado.
        dif = f["indice"] - f["mediana"]
        if abs(dif) < 0.005:
            glosa = t("fm_igual_mediana", lg)
        else:
            glosa = t("fm_sobre_mediana" if dif > 0 else "fm_bajo_mediana", lg,
                      cuanto=metrics._miles(abs(dif), 3, lg))

        piezas = [
            dato(metrics._miles(f["indice"], 3, lg), t("fm_indice", lg), glosa),
            dato(f"{f['puesto']} / {f['de']}", t("fm_puesto", lg),
                 t("fm_puesto_det", lg, top=pais_label(f["mas_propio"]["pais"], lg),
                   fondo=pais_label(f["mas_global"]["pais"], lg))),
        ]
        cuota = f.get("cuota")
        if cuota:
            piezas.append(dato(
                metrics.fmt_pct(cuota["valor"], 1, lg), t("fm_cuota", lg),
                t("fm_cuota_det", lg, puesto=cuota["puesto"], de=cuota["de"],
                  mediana=metrics.fmt_pct(cuota["mediana"], 1, lg)),
            ))
        gem = f.get("gemelo")
        if gem:
            piezas.append(dato(
                pais_label(gem["pais"], lg), t("fm_gemelo", lg),
                t("fm_gemelo_det", lg,
                  pct=metrics.fmt_pct(gem["solapamiento"], 1, lg)),
            ))

        return ui.card(
            ui.card_header(t("fm_titulo", lg, pais=pais_label(pais, lg))),
            ui.div(*piezas, class_="fm-fila"),
            ui.div(t("fm_pie", lg), class_="fm-pie"),
            class_="fm-card mb-3",
        )

    @render.data_frame
    def tabla_titulos():
        lg = lang()
        df = titulos_con_alcance()
        if df.empty:
            return render.DataGrid(pd.DataFrame({t("sin_datos", lg): []}))
        return render.DataGrid(
            _armar_tabla_titulos(df, lg, limite=400, crudo=False),
            filters=True, height="520px",
        )

    @render.download(
        filename=lambda: (
            f"titulos - {mercado()} - {dt.date.today():%Y%m%d}.csv"
        )
    )
    def bajar_titulos():
        """Lo que está en pantalla, pero utilizable en una planilla.

        Dos diferencias deliberadas con la tabla, y las dos a favor de quien
        descarga:

        - **Van todas las filas**, no las 400 de la vista. El tope existe
          para que la grilla no se arrastre; en un archivo no pinta nada, y
          quien baja datos los quiere completos.
        - **Los números van crudos**, no formateados. «97,3%» en una celda
          no se puede sumar. El formato es para leer en pantalla; el
          archivo es para calcular.
        """
        lg = lang()
        df = titulos_con_alcance()
        if df.empty:
            yield ""
            return
        tabla = _armar_tabla_titulos(df, lg, limite=None, crudo=True)
        # En castellano la coma es el separador decimal, así que un CSV
        # separado por comas abre como una sola columna en un Excel en
        # español. Por eso punto y coma, que es lo que ese Excel espera.
        sep = ";" if lg == "es" else ","
        # El BOM no es decorativo: sin él, Excel en Windows lee el UTF-8
        # como ANSI y «Japón» aparece como «JapÃ³n».
        yield "\ufeff" + tabla.to_csv(
            index=False, sep=sep, decimal="," if lg == "es" else ".",
        )

    # ----------------------------------------------------------------- #
    # Calidad de datos
    # ----------------------------------------------------------------- #
    # Va acá y no junto a los otros módulos: recibe `ranking_sin_filtro_pais`
    # y `mercado`, que se definen más abajo en este mismo cuerpo. Llamarlo
    # antes levanta UnboundLocalError apenas abre la sesión.
    # Va acá abajo, como `laminas_server`, porque necesita
    # `ranking_sin_filtro_pais`, que se define más adelante en el cuerpo.
    inicio_server(
        "inicio",
        datos=datos,
        ranking_sin_filtro=ranking_sin_filtro_pais,
        semanas_filtro=semanas_filtro,
        lang=lang,
        activa=reactive.calc(lambda: vista() == "inicio"),
        destino=destino_portada,
        idioma=idioma_portada,
        tk=tk,
        sello=_sello_draft,
    )

    modelo_server(
        "modelo",
        datos=datos,
        mercado=mercado,
        lang=lang,
        tk=tk,
        activa=reactive.calc(lambda: vista() == "modelo"),
    )

    trivia_server(
        "trivia",
        datos=datos,
        ranking_sin_filtro=ranking_sin_filtro_pais,
        mercado=mercado,
        lang=lang,
        # Reusa el mismo canal que la portada: el módulo avisa a dónde
        # quiere ir y el padre navega. Llamar a `update_navs` desde adentro
        # no funciona, porque toma el namespace del módulo.
        destino=destino_portada,
        activa=reactive.calc(lambda: vista() == "trivia"),
    )

    laminas_server(
        "laminas",
        datos=datos,
        ranking_filtrado=ranking_filtrado,
        ranking_sin_filtro=ranking_sin_filtro_pais,
        semanas_filtro=semanas_filtro,
        mercado=mercado,
        tk=tk,
        lang=lang,
        activa=en_presentacion,
    )

    calidad_server(
        "calidad",
        lambda: datos()[3],
        lambda: metrics.cobertura_enriquecimiento(ranking_filtrado(), datos()[2]),
        lang,
        origen_calc=lambda: datos()[4],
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
        # `isolate` o el efecto se invalida a sí mismo. Leer `recarga()` acá
        # adentro lo vuelve dependiente de `recarga`; al escribirlo vuelve a
        # correr, `tarea_etl.result()` devuelve el mismo resultado cacheado y
        # escribe otra vez: un ciclo infinito que apila carteles de "Datos
        # actualizados" y recalcula el tablero entero sin parar. Se ve recién
        # después de un ETL exitoso, que es justo el camino que usa Alberto
        # cuando quiere actualizar los datos.
        with reactive.isolate():
            recarga.set(recarga() + 1)
        ui.notification_show("Datos actualizados", type="message", duration=5)


def _pagina_inicio() -> str:
    html = (config.CARPETA_INICIO / "index.html").read_text(encoding="utf-8")
    datos = 'data-netflix="./?ver=netflix"'
    if config.HAY_COCINA:
        datos += ' data-cocina="./?ver=cocina"'
    if config.HAY_ESCUELAS:
        datos += ' data-escuelas="./?ver=escuelas"'
    return html.replace("<body", f"<body {datos}", 1)


def _pagina_proyecto(carpeta, ruta: str, sitio: str) -> str:
    """La cocina o las escuelas, con sus archivos en `<ruta>/` y los datos al día.

    Los datos se leen de GitHub, donde los actualiza su robot: así no hay que
    volver a publicar esta app cada semana. Si GitHub no contesta, se usa la
    copia que viajó con la última publicación.
    """
    html = (carpeta / "index.html").read_text(encoding="utf-8")
    # Las opiniones que esperan permiso son para mirar en la PC: acá no van.
    html = re.sub(r"<script>/\*.*?</script>\n?", "", html, flags=re.S)
    html = re.sub(r'(href|src)="(?!https?:|#|data:)', rf'\1="{ruta}/', html)
    html = re.sub(
        rf'<script src="({ruta}/datos\.js[^"]*)"></script>',
        lambda m: (f'<script src="{sitio}datos.js"></script>\n'
                   "<script>window.DATOS || document.write('<script src=\""
                   + m.group(1) + "\"><\\/script>')</script>"),
        html, count=1)
    return html.replace("<body", f'<body data-ruta="{ruta}/" data-inicio="./?" '
                                 'data-netflix="./?ver=netflix&amp;"', 1)


class _Sitio(App):
    """El sitio de Alberto, entero en una sola dirección.

    Lo pidió el 2026-12-31: su link de producción abre el inicio y los
    proyectos son secciones. `/` muestra el inicio, `/?ver=netflix` este
    tablero, `/?ver=cocina` la cocina y `/?ver=escuelas` las escuelas. Salvo
    el tablero, son páginas fijas: no abren una sesión de Shiny.
    """

    async def __call__(self, scope, receive, send):
        if (
            config.HAY_INICIO
            and scope["type"] == "http"
            and scope["path"].removeprefix(scope.get("root_path", "")) in ("", "/")
        ):
            ver = parse_qs(scope["query_string"].decode()).get("ver", [""])[0]
            if ver != "netflix":
                if ver == "cocina" and config.HAY_COCINA:
                    pagina = _pagina_proyecto(config.CARPETA_COCINA, "cocina", config.SITIO_COCINA)
                elif ver == "escuelas" and config.HAY_ESCUELAS:
                    pagina = _pagina_proyecto(config.CARPETA_ESCUELAS, "escuelas", config.SITIO_ESCUELAS)
                else:
                    pagina = _pagina_inicio()
                await HTMLResponse(pagina)(scope, receive, send)
                return
        await super().__call__(scope, receive, send)


_ESTATICOS = {}
if config.HAY_INICIO:
    _ESTATICOS["/"] = config.CARPETA_INICIO
if config.HAY_COCINA:
    _ESTATICOS["/cocina"] = config.CARPETA_COCINA
if config.HAY_ESCUELAS:
    _ESTATICOS["/escuelas"] = config.CARPETA_ESCUELAS

app = _Sitio(app_ui, server, static_assets=_ESTATICOS or None)
