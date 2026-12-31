"""El resumen que lee la página de inicio."""
from pathlib import Path

import pandas as pd

from src.etl import resumen

RAIZ = Path(__file__).resolve().parents[1]


def _ranking():
    filas = []
    for s in pd.date_range("2025-01-05", periods=60, freq="7D"):
        for p, propio in (("Argentina", "A"), ("Japan", "J")):
            for c in ("TV", "Films"):
                filas += [(s, p, c, 1, "Todos"), (s, p, c, 2, propio), (s, p, c, 3, propio)]
    return pd.DataFrame(filas, columns=["semana", "pais", "categoria", "puesto", "titulo"])


def test_cuenta_paises_y_no_temporadas():
    r = resumen.armar(_ranking())
    tv = r["top"]["TV"]
    assert dict(map(tuple, tv["titulos"])) == {"Todos": 2, "A": 1, "J": 1}
    assert [x[0] for x in tv["paises"]["Argentina"]] == [1, 2, 3]
    assert r["paises"]["Japan"][0] == "Japón" and r["semanas"] == 60


def test_el_bot_lo_guarda():
    y = (RAIZ / ".github/workflows/actualizar-datos.yml").read_text(encoding="utf-8")
    assert "python -m src.etl.resumen" in y
    assert "git add DATO.md resumen.json" in y
