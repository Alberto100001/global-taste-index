"""Tests de la ficha «mi mercado frente al mundo» (Round 3)."""

from __future__ import annotations

import pandas as pd
import pytest

from src import config, metrics


@pytest.fixture(scope="module")
def datos():
    r = pd.read_parquet(config.RANKING_PARQUET)
    t = pd.read_parquet(config.TITULOS_PARQUET)
    return r[r["semana"] > r["semana"].max() - pd.Timedelta(weeks=52)], t


def test_un_pais_del_medio_aparece_igual(datos):
    """Es la razón de ser de la ficha.

    El ranking dibuja doce arriba y doce abajo: *"si mi cliente está en el
    medio, desaparece"*. Argentina, que es el mercado por defecto, cae en el
    puesto 47 de 93 — en ninguna de las dos puntas.
    """
    r, t = datos
    f = metrics.ficha_mercado(r, t, "Argentina")
    assert f, "la ficha vino vacía justo para el mercado por defecto"
    assert 1 < f["puesto"] < f["de"], f"Argentina no está en el medio: {f['puesto']}"
    assert f["de"] > 80


@pytest.mark.parametrize("pais,esperado", [("Japan", 1), ("Serbia", 93)])
def test_los_extremos_dan_el_primero_y_el_ultimo(datos, pais, esperado):
    r, t = datos
    f = metrics.ficha_mercado(r, t, pais)
    assert f["puesto"] == esperado, f"{pais}: {f['puesto']}"


def test_cada_pais_tiene_un_puesto_distinto_salvo_empate(datos):
    """Un ranking con dos países en el mismo puesto sin empatar está mal."""
    r, t = datos
    orden = metrics.ranking_paises_por_gusto(r)
    puestos = []
    for pais in orden["pais"].head(12):
        puestos.append(metrics.ficha_mercado(r, t, str(pais))["puesto"])
    assert puestos == sorted(puestos)
    assert puestos[0] == 1


def test_los_empates_comparten_puesto_y_no_inventan_orden():
    """Dos primeros y ningún segundo, que es como se leen los rankings.

    Hacen falta varias semanas: un país con pocas no entra al ranking, porque
    el promedio de tres puntos no mide un gusto, mide ruido.
    """
    filas = []
    for sem in pd.date_range("2026-01-04", periods=config.SENAL_MIN_SEMANAS_PAIS + 2,
                             freq="7D"):
        for pais, t1, t2 in (("A", "x", "y"), ("B", "x", "y"), ("C", "x", "z")):
            for puesto, titulo in ((1, t1), (2, t2)):
                filas.append({"semana": sem, "pais": pais, "titulo": titulo,
                              "clave": titulo, "puesto": puesto,
                              "categoria": "Films"})
    r = pd.DataFrame(filas)
    f_a = metrics.ficha_mercado(r, pd.DataFrame(), "A")
    f_b = metrics.ficha_mercado(r, pd.DataFrame(), "B")
    assert f_a["indice"] == f_b["indice"]
    assert f_a["puesto"] == f_b["puesto"], "mismo índice y distinto puesto"


def test_un_pais_que_no_esta_no_devuelve_una_ficha_a_medias(datos):
    """Antes de mostrar media ficha, no mostrar ninguna."""
    r, t = datos
    assert metrics.ficha_mercado(r, t, "Narnia") == {}
    assert metrics.ficha_mercado(r, t, "") == {}
    assert metrics.ficha_mercado(pd.DataFrame(), t, "Argentina") == {}


def test_el_puesto_se_cuenta_sobre_los_paises_de_la_ventana(datos):
    """No sobre los 93 de siempre: el filtro puede dejar menos."""
    r, t = datos
    recorte = r[r["pais"].isin(["Argentina", "Uruguay", "Chile", "Japan"])]
    f = metrics.ficha_mercado(recorte, t, "Argentina")
    assert f["de"] == 4, f["de"]
    assert 1 <= f["puesto"] <= 4


def test_la_cuota_puede_faltar_sin_romper_la_ficha(datos):
    """Depende de que el cruce con TMDB sepa el país de origen."""
    r, _ = datos
    f = metrics.ficha_mercado(r, pd.DataFrame(), "Argentina")
    assert f, "sin títulos la ficha tiene que salir igual"
    assert "cuota" not in f
    assert f["puesto"] >= 1


def test_el_gemelo_no_es_el_propio_pais(datos):
    r, t = datos
    for pais in ("Argentina", "Japan", "Serbia"):
        g = metrics.ficha_mercado(r, t, pais).get("gemelo")
        if g:
            assert g["pais"] != pais
            assert 0 <= g["solapamiento"] <= 100


def test_la_mediana_parte_a_los_paises_por_la_mitad(datos):
    r, t = datos
    f = metrics.ficha_mercado(r, t, "Argentina")
    orden = metrics.ranking_paises_por_gusto(r)
    arriba = (orden["indice_local"] > f["mediana"]).sum()
    abajo = (orden["indice_local"] < f["mediana"]).sum()
    assert abs(arriba - abajo) <= 1, (arriba, abajo)


def test_la_ficha_traduce_los_nombres_de_pais():
    """La ficha decía «De Japan, el más propio» en español.

    `ficha_mercado` devuelve los nombres como vienen del dato, en inglés;
    quien los muestra tiene que pasarlos por `pais_label`. Se comprueba sobre
    el código, porque el nombre crudo y el traducido coinciden en la mayoría
    de los países —Uruguay, Chile— y un test con Argentina no lo veía.
    """
    import pathlib
    import re

    fuente = pathlib.Path("app.py").read_text(encoding="utf-8")
    i = fuente.index("def ficha_mercado():")
    cuerpo = fuente[i:fuente.index("@render", i + 10)]
    crudos = re.findall(r'(?<!pais_label\()\b\w+\["pais"\]', cuerpo)
    assert not crudos, f"nombres de pais sin traducir en la ficha: {crudos}"
