"""Tests de la portada: que las puertas lleven a algún lado."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
INICIO = (RAIZ / "src" / "modules" / "inicio.py").read_text(encoding="utf-8")
APP = (RAIZ / "app.py").read_text(encoding="utf-8")


def _puertas() -> list[str]:
    """Los ids que la portada dibuja como puerta."""
    return re.findall(r'_puerta\(\s*"([^"]+)"', INICIO)


def _escuchados() -> set[str]:
    """Los ids que el servidor de la portada realmente escucha."""
    return set(re.findall(r"@reactive\.event\(input\.(\w+)\)", INICIO))


def test_la_portada_ofrece_las_cuatro_vistas():
    """El modelo y la trivia vivían sólo en la banda, que no se ve desde acá.

    Quien llegaba a la portada y se iba no se enteraba nunca de que existían.
    """
    puertas = _puertas()
    assert len(puertas) == 4, puertas
    assert {"ir_presentacion", "ir_tablero", "ir_modelo_p", "ir_trivia_p"} == set(puertas)


@pytest.mark.parametrize("puerta", _puertas())
def test_cada_puerta_tiene_quien_la_escuche(puerta):
    """Una puerta sin handler se dibuja perfecta y no hace nada al clic.

    Ya pasó en este módulo —el id salía sin el namespace del módulo— y es la
    peor forma de romperse, porque no hay error en ningún lado: el botón está,
    se ilumina al pasar el mouse, y el clic cae al vacío.
    """
    assert puerta in _escuchados(), f"nadie escucha {puerta}"


@pytest.mark.parametrize("destino", ["tablero", "presentacion", "modelo", "trivia"])
def test_el_destino_que_pide_la_portada_existe_como_panel(destino):
    """La portada pide un nombre y el padre llama `_ir(ese nombre)`.

    Si el panel no se llama así, la navegación falla en silencio: la vista
    no cambia y nadie se entera.
    """
    assert f'value="{destino}"' in APP, f"no hay panel {destino}"


def test_cada_puerta_dice_adonde_va():
    """Un botón sin subtítulo obliga a adivinar qué hay del otro lado."""
    for clave in ("inicio_puerta_pres", "inicio_puerta_tab",
                  "inicio_puerta_mod", "inicio_puerta_triv"):
        assert f'"{clave}_sub"' in (RAIZ / "src" / "i18n.py").read_text(
            encoding="utf-8"
        ), f"falta el subtitulo de {clave}"


def test_las_marcas_no_salen_a_internet():
    """Son la primera pantalla que alguien ve.

    Un `<img>` contra un servidor ajeno es una petición más que puede tardar
    o no llegar, y deja la portada a medio dibujar.
    """
    marcas = INICIO.split("_MARCAS = {", 1)[1]
    assert "http" not in marcas.split("\n}", 1)[0], "una marca apunta afuera"


def test_cada_vista_tiene_su_marca():
    for clave in ("presentacion", "tablero", "modelo", "trivia"):
        assert f'"{clave}": _SVG' in INICIO or f'"{clave}": ' in INICIO
