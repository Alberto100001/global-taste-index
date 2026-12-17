"""Tests de las dos mejoras del Round 1: la implicancia y la escala."""

from __future__ import annotations

import pandas as pd
import pytest

from src import config, narrative


@pytest.fixture(scope="module")
def vinetas_reales():
    r = pd.read_parquet(config.RANKING_PARQUET)
    g = pd.read_parquet(config.GLOBAL_PARQUET)
    t = pd.read_parquet(config.TITULOS_PARQUET)
    ult = r[r["semana"] > r["semana"].max() - pd.Timedelta(weeks=52)]
    salida = {}
    for lg in ("es", "en"):
        h = narrative.hallazgos(ult, g, t, lang=lg)
        v = narrative.vinetas(h, lg)
        salida[lg] = v["mejor"] + v["alerta"]
    return salida


@pytest.mark.parametrize("lang", ["es", "en"])
def test_toda_vineta_dice_que_hacer_con_el_dato(vinetas_reales, lang):
    """Es la diferencia entre un hallazgo y una conclusión.

    Lo pidió el Round 1 y lo repitieron el 3, el 4 y el 5. Una viñeta sin
    implicancia deja al lector con un número y sin decisión.
    """
    sin = [b["texto"][:60] for b in vinetas_reales[lang]
           if not b.get("implicancia")]
    assert not sin, f"viñetas sin implicancia: {sin}"


@pytest.mark.parametrize("lang", ["es", "en"])
def test_el_hecho_y_la_lectura_no_son_el_mismo_texto(vinetas_reales, lang):
    """Si la implicancia repite el hallazgo, no agrega nada."""
    for b in vinetas_reales[lang]:
        assert b["implicancia"].strip() != b["texto"].strip()


@pytest.mark.parametrize("lang", ["es", "en"])
def test_el_indice_nunca_aparece_sin_su_referencia(vinetas_reales, lang):
    """«0,866» solo no dice si es mucho.

    La escala que sirve es la observada: ningún país llega a 1 ni baja de
    0,39, así que leer el índice contra el 1 teórico hace parecer parejo a
    todo el mundo cuando no lo es.
    """
    marca = "otro extremo" if lang == "es" else "other end"
    indices = [b for b in vinetas_reales[lang]
               if "gusto más propio" in b["texto"]
               or "most distinctive taste" in b["texto"]
               or "menos se despega" in b["texto"]
               or "drifts least" in b["texto"]]
    assert indices, "no salió ninguna viñeta del índice"
    for b in indices:
        assert marca in b["texto"], b["texto"]


def test_la_escala_no_compara_un_pais_consigo_mismo():
    """«Japón... 0,866, de 0,396 (Serbia) a 0,866 (Japón)» se lee como un error.

    Las dos viñetas del índice hablan siempre de un extremo, así que nombrar
    el rango entero repite al propio sujeto.
    """
    gusto = {"mas_propio": {"pais": "Japón", "indice": 0.866},
             "mas_global": {"pais": "Serbia", "indice": 0.396}}
    for pais in ("Japón", "Serbia"):
        texto = narrative._escala(gusto, "es", pais)
        assert texto.count(pais) == 0, f"{pais} se nombra a sí mismo: {texto}"
        assert texto.strip(), "no quedó ninguna referencia"


def test_un_pais_del_medio_si_recibe_el_rango_entero():
    """Ahí el rango completo es justo lo que falta."""
    gusto = {"mas_propio": {"pais": "Japón", "indice": 0.866},
             "mas_global": {"pais": "Serbia", "indice": 0.396}}
    texto = narrative._escala(gusto, "es", "Argentina")
    assert "Japón" in texto and "Serbia" in texto


def test_sin_extremos_no_se_inventa_una_referencia():
    assert narrative._escala({}, "es") == ""
    assert narrative._escala({"mas_propio": {"pais": "X", "indice": 0.5}}, "es") == ""


def test_un_solo_pais_comparable_no_tiene_rango():
    """Con un país, el mínimo y el máximo son el mismo: no hay escala."""
    gusto = {"mas_propio": {"pais": "Japón", "indice": 0.866},
             "mas_global": {"pais": "Japón", "indice": 0.866}}
    assert narrative._escala(gusto, "es") == ""


def test_la_implicancia_se_dibuja_aparte_del_hallazgo():
    """Van separadas para que se pueda señalar cuál es el hecho y cuál la lectura."""
    from pathlib import Path

    panel = (Path(__file__).resolve().parents[1]
             / "src" / "modules" / "narrative_panel.py").read_text(encoding="utf-8")
    assert "vineta-implica" in panel
    assert 'item.get("implicancia")' in panel, (
        "tiene que ser opcional: las viñetas del modelo no la traen"
    )
