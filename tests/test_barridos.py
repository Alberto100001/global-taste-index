"""Tests de la lámina de los barridos completos."""

from __future__ import annotations

import pandas as pd
import pytest

from src import config, metrics


@pytest.fixture(scope="module")
def ranking():
    return pd.read_parquet(config.RANKING_PARQUET)


def test_el_denominador_es_el_padron_de_esa_semana(ranking):
    """Nunca «número uno en 94 de 93 países».

    El padrón cambia a lo largo de la serie: en 2021 había 94 países con
    datos y hoy hay 93. Usar el total de hoy para una semana de 2021 da un
    absurdo impreso en pantalla, y ya pasó una vez en la trivia.
    """
    serie = metrics.dominio_semanal(ranking)
    assert not serie.empty
    malas = serie[serie["paises"] > serie["de"]]
    assert malas.empty, f"más países que el padrón en:\n{malas}"
    assert (serie["share"] <= 1.0).all()
    assert (serie["share"] > 0).all()


def test_una_semana_por_fila(ranking):
    serie = metrics.dominio_semanal(ranking)
    assert serie["semana"].is_unique
    assert serie["semana"].is_monotonic_increasing
    assert len(serie) == ranking["semana"].nunique()


def test_el_titulo_de_cada_semana_es_el_que_mas_paises_tuvo(ranking):
    """Comprobado contra el dato crudo, semana por semana, en una muestra."""
    serie = metrics.dominio_semanal(ranking).set_index("semana")
    muestra = list(serie.index[::40])
    assert muestra
    for s in muestra:
        w = ranking[(ranking["semana"] == s) & (ranking["puesto"] == 1)]
        # Por lista: Netflix publica una de películas y otra de series.
        real = w.groupby(["categoria", "titulo"], observed=True)["pais"].nunique().max()
        assert int(serie.loc[s, "paises"]) == int(real), f"semana {s}"


def test_un_empate_se_resuelve_igual_en_cada_corrida(ranking):
    """Sin desempate estable, la lámina diría un título distinto por visita."""
    a = metrics.dominio_semanal(ranking)
    b = metrics.dominio_semanal(ranking.sample(frac=1.0, random_state=7))
    pd.testing.assert_frame_equal(
        a.reset_index(drop=True), b.reset_index(drop=True)
    )


def test_la_lamina_usa_el_historico_y_no_la_ventana(ranking):
    """El riesgo concreto de esta lámina.

    El resto de la presentación respeta el filtro de período. Si ésta lo
    respetara, con el filtro por defecto de 52 semanas los cuatro barridos
    —de 2021 y de 2025— quedarían fuera y la lámina afirmaría que nunca
    pasó. Se comprueba que el código tome `datos()[0]`, el ranking entero.
    """
    from pathlib import Path

    fuente = (Path(__file__).resolve().parents[1] / "src" / "modules"
              / "presentacion.py").read_text(encoding="utf-8")
    assert "metrics.dominio_semanal(datos()[0])" in fuente, (
        "los barridos no se están calculando sobre el histórico completo"
    )

    # Y que de verdad importe: con la ventana por defecto no hay ninguno.
    ultimas = sorted(ranking["semana"].unique())[-52:]
    ventana = metrics.dominio_semanal(ranking[ranking["semana"].isin(ultimas)])
    assert ventana[ventana["share"] >= 1.0].empty, (
        "si la ventana ya contuviera un barrido, este test no probaría nada"
    )
    entero = metrics.dominio_semanal(ranking)
    assert not entero[entero["share"] >= 1.0].empty


def test_la_lamina_se_arma_y_no_deja_huecos(ranking):
    """Las dos fichas, el gráfico y ningún `{hueco}` sin llenar."""
    from src import narrative, theme
    from src.modules.presentacion import TOTAL_LAMINAS, _construir

    semanas = sorted(ranking["semana"].unique())[-52:]
    base = ranking[ranking["semana"].isin(semanas)]
    titulos = pd.read_parquet(config.TITULOS_PARQUET)
    glob = pd.read_parquet(config.GLOBAL_PARQUET)
    gusto = metrics.ranking_paises_por_gusto(base)
    tapas = {
        str(f.titulo): str(f.poster_path)
        for f in titulos.dropna(subset=["poster_path"]).itertuples()
    }
    lamina = _construir(
        TOTAL_LAMINAS - 2, lg="es", paleta=theme.CLARO,
        h=narrative.hallazgos(base, glob, titulos, "es"),
        base=base, foco="Argentina", sem=semanas,
        af=metrics.afinidad_por_titulo(base, "Argentina"),
        gem=metrics.mercados_gemelos(base, "Argentina"),
        curva=metrics.curva_de_vida(base), curva_global=metrics.curva_de_vida(base),
        desglose=metrics.desglose_del_indice(base, "Argentina"),
        gusto=gusto, pais_expl="Argentina", tapas=tapas, seleccion=[],
        barridos=metrics.dominio_semanal(ranking),
    )
    for campo in (lamina.rotulo, lamina.titular, lamina.pie):
        assert "{" not in campo, f"hueco sin llenar: {campo}"
    assert lamina.figura is not None
    assert len(lamina.fichas) == 2, "faltan las carátulas de los dos títulos"
    for f in lamina.fichas:
        assert f.url, f"sin carátula: {f.titulo}"


def test_sin_barridos_la_lamina_lo_dice_en_vez_de_mentir():
    """Si un día no hubiera ninguno, el texto tiene que cambiar."""
    from src import narrative, theme
    from src.modules.presentacion import TOTAL_LAMINAS, _construir
    from src.i18n import t

    falsa = pd.DataFrame({
        "semana": pd.to_datetime(["2026-01-04", "2026-01-11"]),
        "titulo": ["A", "B"], "paises": [50, 60], "de": [93, 93],
        "share": [50 / 93, 60 / 93],
    })
    vacio = pd.DataFrame(columns=["pais", "semana", "titulo", "puesto"])
    lamina = _construir(
        TOTAL_LAMINAS - 2, lg="es", paleta=theme.CLARO, h={},
        base=vacio, foco="Argentina", sem=[],
        af=pd.DataFrame(), gem=pd.DataFrame(), curva=pd.DataFrame(),
        curva_global=pd.DataFrame(), desglose=pd.DataFrame(),
        gusto=pd.DataFrame(), pais_expl="Argentina", tapas={}, seleccion=[],
        barridos=falsa,
    )
    # Se compara contra el texto RELLENADO, no contra la plantilla: la
    # plantilla todavía tiene {semanas} y nunca va a coincidir.
    esperado = t("lam_barr_ninguno", "es", semanas="2")
    assert lamina.titular == esperado, lamina.titular
    assert not lamina.fichas


def test_ningun_titular_lleva_html():
    """El titular se dibuja escapado; el pie, con `ui.HTML`.

    Poner un `<b>` en un titular no da error: imprime «<b>4 times</b>» tal
    cual, a cuerpo 30, en la lámina que alguien está proyectando. Pasó con
    ésta.
    """
    import re

    from src.i18n import TEXTOS

    sucios = [
        (idioma, clave)
        for idioma, textos in TEXTOS.items()
        for clave, valor in textos.items()
        if "titular" in clave and isinstance(valor, str)
        and re.search(r"<[a-z/][^>]*>", valor)
    ]
    assert not sucios, f"titulares con HTML: {sucios}"
