# -*- coding: utf-8 -*-
"""Las formas propias de la presentación.

Cinco láminas seguidas traían la misma barra horizontal celeste, y ninguna
emparejaba su forma con lo que decía su titular. Estos tests fijan lo que se
arregló, porque es la clase de cosa que un rediseño deshace sin querer.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from src import charts, config, metrics, theme

PALETAS = [theme.CLARO, theme.OSCURO]


@pytest.fixture(scope="module")
def ranking():
    r = pd.read_parquet(config.RANKING_PARQUET)
    sem = sorted(r["semana"].unique())[-52:]
    return r[r["semana"].isin(sem)]


# --- La grilla de países ---------------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_la_grilla_dibuja_un_cuadrado_por_pais(tk):
    """93 países son 93 cuadrados: ni uno más, ni uno menos."""
    total = [f"P{n}" for n in range(93)]
    con = total[:64]
    fig = charts.grilla_de_paises(con, total, tk, "es")
    puntos = sum(len(tr.x) for tr in fig.data)
    assert puntos == 93, f"dibujó {puntos} cuadrados de 93"
    llenos = [tr for tr in fig.data if tr.marker.color == tk["acento"]]
    assert len(llenos) == 1 and len(llenos[0].x) == 64


@pytest.mark.parametrize("tk", PALETAS)
def test_la_grilla_distingue_los_dos_grupos_sin_el_color(tk):
    """Dos grupos y una leyenda: identificarlos sólo por color no alcanza."""
    fig = charts.grilla_de_paises(["A"], ["A", "B"], tk, "es")
    assert fig.layout.showlegend, "la grilla tiene dos grupos y ninguna leyenda"
    assert all(tr.name for tr in fig.data), "hay una traza sin nombre"


def test_la_grilla_aguanta_que_no_haya_ninguno_marcado():
    fig = charts.grilla_de_paises([], ["A", "B", "C"], theme.OSCURO, "es")
    assert sum(len(tr.x) for tr in fig.data) == 3


# --- El enjambre de gusto --------------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_el_enjambre_muestra_todos_los_paises(tk, ranking):
    """La barra que reemplaza mostraba 24 de 93.

    Ése era el problema de fondo: el titular hablaba de los dos extremos y el
    gráfico escondía a dos tercios del mundo, incluido el mercado de quien
    mira si caía en el medio.
    """
    gusto = metrics.ranking_paises_por_gusto(ranking)
    fig = charts.enjambre_de_gusto(gusto, tk, "es",
                                   nombrados=[str(gusto.iloc[0]["pais"])])
    puntos = sum(len(tr.x) for tr in fig.data)
    assert puntos == len(gusto), f"dibujó {puntos} de {len(gusto)} países"


def test_el_enjambre_nombra_a_los_que_el_titular_nombra(ranking):
    gusto = metrics.ranking_paises_por_gusto(ranking)
    dos = [str(gusto.iloc[0]["pais"]), str(gusto.iloc[-1]["pais"])]
    fig = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es", nombrados=dos)
    escritos = [x for tr in fig.data for x in (tr.text or []) if x]
    assert len(escritos) == 2, f"escribió {escritos}"


def test_el_enjambre_no_cambia_de_forma_entre_recargas(ranking):
    """La dispersión vertical es determinista, no aleatoria.

    Un `random` haría que el gráfico se viera distinto en cada recarga sin
    que hubiera cambiado un solo dato, y en una presentación eso se nota.
    """
    gusto = metrics.ranking_paises_por_gusto(ranking)
    a = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    b = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    assert [list(t.y) for t in a.data] == [list(t.y) for t in b.data]


# --- El divergente ---------------------------------------------------------
def test_el_divergente_parte_en_lo_esperable():
    """1× cae en el cero del gráfico: a un lado de más, al otro de menos."""
    df = pd.DataFrame({"titulo": ["a", "b", "c"], "afinidad": [4.0, 1.0, 0.25]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    por_titulo = {t: x for tr in fig.data for t, x in zip(tr.y, tr.x)}
    assert por_titulo["b"] == pytest.approx(0.0), "1× no cayó en el cero"
    assert por_titulo["a"] > 0 and por_titulo["c"] < 0


def test_el_divergente_pesa_igual_los_dos_lados():
    """0,5× y 2× están igual de lejos de lo esperable, cada uno para su lado.

    En escala lineal no: 0,5× mide 0,5 y 2× mide 1, así que con un 20× en la
    misma lámina los que rinden de menos quedaban en un píxel y la mitad del
    titular no se veía.
    """
    df = pd.DataFrame({"titulo": ["mitad", "doble"], "afinidad": [0.5, 2.0]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    por_titulo = {t: x for tr in fig.data for t, x in zip(tr.y, tr.x)}
    assert abs(por_titulo["mitad"]) == pytest.approx(abs(por_titulo["doble"]))


def test_el_divergente_pinta_cada_lado_de_su_color():
    df = pd.DataFrame({"titulo": list("abcd"), "afinidad": [8.0, 2.0, 0.5, 0.1]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    colores = {tr.marker.color for tr in fig.data}
    assert colores == {theme.OSCURO["acento"], theme.OSCURO["principal"]}


def test_el_divergente_no_explota_con_una_afinidad_de_cero():
    """Un título que no apareció nunca da 0, y log2(0) es menos infinito."""
    df = pd.DataFrame({"titulo": ["a", "b"], "afinidad": [0.0, 3.0]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    todos = [x for tr in fig.data for x in tr.x]
    assert all(math.isfinite(x) for x in todos), todos


# --- Los barridos ----------------------------------------------------------
def test_los_barridos_nombran_cada_titulo_una_sola_vez():
    """Cuatro barridos, dos títulos: escribir los cuatro nombres se pisaba."""
    assert charts._rotular_una_vez(["X", "X", "Y", "Y"]) == ["X", "", "Y", ""]


def test_el_techo_de_los_barridos_no_es_punteado():
    """El 100% de los barridos es el techo real, no una proyección.

    Punteado se leía como un umbral o una tendencia a futuro. (La diagonal
    del gráfico de calibración sí sigue punteada, y con razón: ahí la línea
    es el ideal contra el que se compara, no un dato.)
    """
    serie = pd.DataFrame({
        "semana": pd.to_datetime(["2021-07-04", "2021-11-14"]),
        "share": [0.8, 1.0], "titulo": ["A", "B"],
        "paises": [70, 94], "de": [90, 94],
    })
    fig = charts.barridos(serie, theme.OSCURO, "es")
    techos = [f for f in (fig.layout.shapes or [])
              if getattr(f.line, "dash", None) == "dash"]
    assert not techos, "el techo de los barridos volvió a ser punteado"


# --- Lo que vale para todas ------------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_las_formas_nuevas_sobreviven_a_un_dataframe_vacio(tk):
    vacio = pd.DataFrame(columns=["titulo", "afinidad", "pais", "indice_local"])
    assert charts.afinidad_divergente(vacio, tk, "es") is not None
    assert charts.enjambre_de_gusto(vacio, tk, "es") is not None
    assert charts.grilla_de_paises([], [], tk, "es") is not None


def test_el_enjambre_dice_donde_esta_la_mediana(ranking):
    """Sin la mediana el enjambre es una nube: se ve que se amontonan y no
    contra qué. Con la línea cada punto tiene un lado."""
    gusto = metrics.ranking_paises_por_gusto(ranking)
    fig = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    textos = [a.text for a in (fig.layout.annotations or [])]
    assert any("0," in x for x in textos), textos
    lineas = [f for f in (fig.layout.shapes or []) if f.type == "line"]
    assert lineas, "no hay línea de mediana"
    esperada = float(gusto["indice_local"].median())
    assert lineas[0].x0 == pytest.approx(esperada)


def test_el_enjambre_escribe_la_mediana_en_el_idioma_que_toca():
    """0,477 en español y 0.477 en inglés: la coma decimal es del idioma."""
    assert charts.metrics_miles(0.477, "es") == "0,477"
    assert charts.metrics_miles(0.477, "en") == "0.477"


# --- Que la lámina entre en la pantalla ------------------------------------
def test_la_lamina_se_encuadra_sola_al_pasar():
    """Medido en el navegador: el cromado ocupa 461 px de 1000.

    Sin encuadrar, cada lámina obligaba a scrollear a mano, y una
    presentación que se scrollea no se lee como una presentación. Con el
    encuadre, las nueve caen a 12 px del tope y entran enteras.
    """
    from src.modules import presentacion

    fuente = presentacion.JS_LAMINAS if hasattr(presentacion, "JS_LAMINAS") else ""
    if not fuente:
        ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
        fuente = ruta.read_text(encoding="utf-8")
    assert "function encuadrar" in fuente
    assert "lam-siguiente" in fuente and "lam-anterior" in fuente


def test_hay_aire_abajo_para_que_la_lamina_pueda_subir():
    """El encuadre no alcanza sin margen: el scroll llegaba a 325 de 398.

    Es la clase de línea de CSS que alguien borra por parecer decorativa.
    """
    app = (config.APP_DIR / "app.py").read_text(encoding="utf-8")
    assert ".lam-caja { margin-bottom:" in app, (
        "sin el margen de abajo la lámina más alta vuelve a quedar cortada"
    )


def test_el_boton_de_pantalla_completa_tiene_nombre():
    """Era un ícono solo, y por eso nadie sabía que la presentación ya podía
    ocupar la pantalla entera."""
    from src.i18n import TEXTOS

    assert TEXTOS["es"]["pantalla_completa"]
    assert TEXTOS["en"]["pantalla_completa"]
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert "texto_pantalla" in fuente
