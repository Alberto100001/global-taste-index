"""Tests del script de publicación.

El 2026-12-17 se publicó confiando en `.rscignore` y rsconnect lo ignoró:
subieron 24.385 archivos en vez de 29, con el `.env` adentro. No hubo ningún
error. Estos tests existen para que la lista de exclusiones del script no
vuelva a quedarse corta en silencio.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = (RAIZ / "publicar.ps1").read_text(encoding="utf-8")


def _excluidos() -> set[str]:
    """Lo que el script le pasa a rsconnect con -x."""
    bloque = SCRIPT.split("$fuera = @(", 1)[1].split(")", 1)[0]
    return set(re.findall(r'"([^"]+)"', bloque))


def test_las_claves_nunca_viajan():
    """Es el que importa: el .env ya se subió una vez."""
    assert ".env" in _excluidos()


@pytest.mark.parametrize("carpeta", [
    d.name for d in RAIZ.iterdir()
    if d.is_dir() and (d / "Scripts").exists() or
    (d.is_dir() and (d / "pyvenv.cfg").exists())
])
def test_ningun_entorno_local_viaja_al_servidor(carpeta):
    """Cada entorno que existe en disco tiene que estar en la lista.

    Se comprueba contra las carpetas reales y no contra una lista escrita a
    mano, porque el problema aparece justo cuando alguien crea un entorno
    nuevo y nadie se acuerda de este archivo. El `.venv` del proyecto son
    480 MB.
    """
    assert carpeta in _excluidos(), (
        f"{carpeta} existe en disco y publicar.ps1 no lo excluye"
    )


def test_el_cache_del_etl_no_viaja():
    """24.324 archivos que el servidor no usa para nada."""
    assert "data/raw" in _excluidos()


def test_lo_que_solo_sirve_para_desarrollar_se_queda():
    for cosa in ("tests", "docs", "requirements-dev.txt"):
        assert cosa in _excluidos(), cosa


def test_el_script_sigue_usando_x_y_no_rscignore():
    """`.rscignore` no lo respeta esta versión de rsconnect (1.34.1).

    Si alguien "simplifica" el script sacando los -x, vuelve el problema
    original, y vuelve sin dar error.
    """
    assert '"-x"' in SCRIPT, "el script dejó de pasar -x"


def test_lo_que_el_servidor_necesita_no_quedo_excluido():
    """Excluir de más rompe la app, y tampoco avisa."""
    excluidos = _excluidos()
    for necesario in ("app.py", "src", "data/processed", "requirements.txt"):
        assert necesario not in excluidos, f"{necesario} no puede quedar afuera"
