"""El resumen que lee la página de inicio de Alberto: `resumen.json`.

La portada del sitio es una página estática y no puede abrir los parquet. Este
paso deja en el repo un archivo chico con lo único que necesita: el Top 10 de
la última semana en cada país, en cuántos países está cada título y el índice
de gusto del último año. Lo corre el bot después de publicar el dato.

    python -m src.etl.resumen                 # lee data/processed
    python -m src.etl.resumen data/remoto     # en la PC, con el dato publicado
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from src import metrics
from src.i18n import PAIS_ES

RAIZ = Path(__file__).resolve().parents[2]


def armar(ranking: pd.DataFrame) -> dict:
    semanas = sorted(ranking["semana"].unique())
    ultima = ranking[ranking["semana"] == semanas[-1]]
    indice = metrics.ranking_paises_por_gusto(ranking[ranking["semana"].isin(semanas[-52:])])
    top = {}
    for categoria, d in ultima.groupby("categoria", observed=True):
        # Un país puede tener dos temporadas del mismo título: van las dos.
        d = d.sort_values("puesto")
        en = d.groupby("titulo", observed=True)["pais"].nunique().sort_values(ascending=False)
        lugar = {t: i for i, t in enumerate(en.index)}
        top[str(categoria)] = {
            "titulos": [[str(t), int(n)] for t, n in en.items()],
            "paises": {str(p): [[int(r.puesto), lugar[r.titulo]] for r in g.itertuples()] for p, g in d.groupby("pais", observed=True)},
        }
    return {
        "hasta": str(semanas[-1])[:10],
        "semanas": len(semanas),
        "paises": {str(p): [PAIS_ES.get(p, str(p)), round(float(v), 3)] for p, v in zip(indice["pais"], indice["indice_local"])},
        "top": top,
    }


def main(carpeta: str = "data/processed") -> None:
    r = armar(pd.read_parquet(RAIZ / carpeta / "ranking_paises.parquet"))
    if len(r["paises"]) < 60 or set(r["top"]) != {"Films", "TV"}:
        raise SystemExit(f"resumen incompleto: {len(r['paises'])} países, {list(r['top'])}")
    (RAIZ / "resumen.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print("resumen:", r["hasta"], len(r["paises"]), "países")


if __name__ == "__main__":
    main(*sys.argv[1:2])
