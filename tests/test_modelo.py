"""Tests del predictor de permanencia."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import modelo


def _ranking(filas):
    return pd.DataFrame(
        filas, columns=["semana", "pais", "titulo", "categoria", "puesto",
                        "semanas_en_top10"]
    ).assign(semana=lambda d: pd.to_datetime(d["semana"]))


def test_el_objetivo_mira_la_semana_siguiente_del_mismo_pais():
    """Un título que sigue en OTRO país no cuenta como que sobrevivió acá."""
    r = _ranking([
        ("2026-01-04", "Argentina", "A", "Films", 1, 1),
        ("2026-01-04", "Chile", "B", "Films", 1, 1),
        ("2026-01-11", "Chile", "A", "Films", 1, 2),   # A se mudó a Chile
        ("2026-01-11", "Chile", "B", "Films", 2, 2),
        ("2026-01-18", "Chile", "B", "Films", 3, 3),
    ])
    casos = modelo.preparar(r)
    a = casos[(casos["pais"] == "Argentina") & (casos["titulo"] == "A")]
    assert len(a) == 1
    assert a["objetivo"].iloc[0] == 0.0, (
        "A no siguió en Argentina; que esté en Chile no es sobrevivir acá"
    )


def test_ninguna_variable_mira_el_futuro():
    """Fuga de información: la falla que hace que un modelo mida precioso
    y no sirva para nada. Se chequea alterando SOLO el futuro y exigiendo
    que las variables de hoy no se muevan.
    """
    base = [
        ("2026-01-04", "Argentina", "A", "Films", 3, 1),
        ("2026-01-11", "Argentina", "A", "Films", 2, 2),
        ("2026-01-18", "Argentina", "A", "Films", 1, 3),
    ]
    otro = base[:-1] + [("2026-01-18", "Argentina", "A", "Films", 9, 3)]

    c1 = modelo.preparar(_ranking(base)).sort_values("semana")
    c2 = modelo.preparar(_ranking(otro)).sort_values("semana")

    primera1 = c1[c1["semana"] == pd.Timestamp("2026-01-04")][modelo.VARIABLES]
    primera2 = c2[c2["semana"] == pd.Timestamp("2026-01-04")][modelo.VARIABLES]
    pd.testing.assert_frame_equal(
        primera1.reset_index(drop=True), primera2.reset_index(drop=True)
    )


def test_la_validacion_es_fuera_de_tiempo():
    """Ninguna semana de prueba puede ser anterior a una de entrenamiento.

    Partir al azar una serie temporal deja futuro en el entrenamiento y
    infla todas las métricas. El corte tiene que ser por fecha.
    """
    rng = np.random.default_rng(0)
    filas = []
    for s in pd.date_range("2024-01-07", periods=60, freq="7D"):
        for p in ("Argentina", "Chile"):
            for puesto in range(1, 11):
                filas.append((s, p, f"T{rng.integers(0, 25)}", "Films",
                              puesto, int(rng.integers(1, 9))))
    r = pd.DataFrame(filas, columns=["semana", "pais", "titulo", "categoria",
                                     "puesto", "semanas_en_top10"])
    m = modelo.entrenar(r, semanas_prueba=10)
    assert m["entrenamiento"]["hasta"] <= m["prueba"]["desde"]
    assert m["prueba"]["hasta"] >= m["prueba"]["desde"]


def test_el_auc_da_lo_que_tiene_que_dar():
    y = np.array([0.0, 0.0, 1.0, 1.0])
    assert modelo._auc(y, np.array([0.1, 0.2, 0.8, 0.9])) == pytest.approx(1.0)
    assert modelo._auc(y, np.array([0.9, 0.8, 0.2, 0.1])) == pytest.approx(0.0)
    # Todo igual: no discrimina nada, y los empates se promedian.
    assert modelo._auc(y, np.array([0.5, 0.5, 0.5, 0.5])) == pytest.approx(0.5)


def test_la_logistica_recupera_los_coeficientes_que_generaron_el_dato():
    """La prueba de que IRLS está bien: se simula con betas conocidos y se
    exige recuperarlos. Sin esto, los p-valores son decoración.
    """
    rng = np.random.default_rng(7)
    n = 40_000
    X = rng.normal(size=(n, 2))
    verdad = np.array([-0.5, 1.5, -0.8])
    eta = verdad[0] + X @ verdad[1:]
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(float)

    r = modelo.ajustar(X, y)
    assert np.allclose(r["beta"], verdad, atol=0.06), r["beta"]
    # Y las dos pendientes tienen que salir significativas.
    assert (r["p"][1:] < 1e-10).all()


def test_una_variable_sin_relacion_sale_no_significativa():
    """El contrapeso del test anterior: si el modelo marcara todo como
    significativo, los p-valores no servirían para descartar nada.
    """
    rng = np.random.default_rng(11)
    n = 20_000
    X = rng.normal(size=(n, 2))
    eta = 0.3 + 1.2 * X[:, 0]          # la columna 1 no entra
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(float)

    r = modelo.ajustar(X, y)
    assert r["p"][1] < 1e-10, "la variable con efecto tiene que ser significativa"
    assert r["p"][2] > 0.01, f"la variable sin efecto salió con p={r['p'][2]}"


def test_la_accuracy_se_compara_contra_el_modelo_tonto():
    """Con tasa base 0,9, acertar el 90% no es mérito: es decir siempre que sí."""
    y = np.concatenate([np.ones(900), np.zeros(100)])
    p = np.full(1000, 0.95)
    d = modelo.diagnosticos(y, p, k=1)
    assert d["accuracy"] == pytest.approx(0.9)
    assert d["accuracy_tonta"] == pytest.approx(0.9)
    assert d["mcfadden_r2"] <= 0.0, (
        "predecir una constante peor que la tasa base no puede dar pseudo-R2 > 0"
    )


def test_una_variable_constante_se_descarta_en_vez_de_romper():
    """Filtrar el tablero a sólo películas deja `es_serie` constante.

    Antes eso terminaba en "Singular matrix" y sin modelo. Ahora la variable
    se saca, queda anotada, y el resto se ajusta igual.
    """
    rng = np.random.default_rng(3)
    filas = []
    for s in pd.date_range("2024-01-07", periods=40, freq="7D"):
        for p in ("Argentina", "Chile"):
            for puesto in range(1, 11):
                filas.append((s, p, f"T{rng.integers(0, 20)}", "Films",
                              puesto, int(rng.integers(1, 9))))
    r = pd.DataFrame(filas, columns=["semana", "pais", "titulo", "categoria",
                                     "puesto", "semanas_en_top10"])
    m = modelo.entrenar(r, semanas_prueba=8)
    assert m, "el modelo tiene que ajustarse igual"
    assert "es_serie" in m["descartadas"]
    assert "es_serie" not in m["variables"]
    # El AUC no se chequea: estos títulos son aleatorios, así que no hay
    # señal que descubrir. Lo que se prueba acá es que ajusta, no que acierte.
    assert m["prueba"]["casos"] > 0


def _luminancia(hexa: str) -> float:
    """Luminancia relativa segun WCAG, para medir contraste."""
    h = hexa.lstrip("#")
    canales = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        canales.append(c / 12.92 if c <= 0.03928
                       else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = canales
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(a: str, b: str) -> float:
    la, lb = _luminancia(a), _luminancia(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


@pytest.mark.parametrize("oscuro", [False, True])
def test_las_series_del_tablero_de_aciertos_se_ven(oscuro):
    """Una serie dibujada en el color del fondo no da error ni aviso.

    Pasó: la línea del modelo tonto salió en `axis` (#383835) sobre fondo
    negro. Plotly la dibujaba, la leyenda decía que estaba, y no se veía.
    Y es justo la comparación que da sentido al gráfico: sin ella, "73,9%
    de aciertos" no quiere decir nada.

    El umbral es 3:1, el mínimo de WCAG para elementos gráficos.
    """
    from src import charts, theme

    tk = theme.tema(oscuro)
    # Los graficos son transparentes (`paper_bgcolor` rgba(0,0,0,0)`), asi
    # que atras puede quedar la tarjeta o la pagina pelada. En la vista del
    # modelo queda la pagina, que es mas oscura. Se exige contra los dos.
    fondos = [tk[k] for k in ("surface", "page") if k in tk]
    fig = charts.aciertos_por_semana(
        [{"semana": "2026-01-04", "casos": 100, "aciertos": 70,
          "accuracy": 0.70, "tasa_base": 0.60},
         {"semana": "2026-01-11", "casos": 100, "aciertos": 75,
          "accuracy": 0.75, "tasa_base": 0.58}],
        tk, "es",
    )
    for traza in fig.data:
        color = traza.line.color
        assert color.startswith("#"), f"{traza.name}: color inesperado {color}"
        c = min(_contraste(color, f) for f in fondos)
        assert c >= 3.0, (
            f"la serie «{traza.name}» tiene contraste {c:.2f}:1 contra el "
            f"fondo del tema {'oscuro' if oscuro else 'claro'}: "
            f"se dibuja pero no se ve"
        )


def test_el_etl_reentrena_el_modelo():
    """Si este paso se cae del ETL, nadie se entera.

    El tablero sigue mostrando datos frescos y la pantalla del modelo sigue
    diciendo «evaluado sobre las 52 semanas hasta diciembre» para siempre.
    Un número viejo presentado como actual es peor que no tener el número.
    """
    from pathlib import Path

    fuente = Path(__file__).resolve().parents[1] / "src" / "etl" / "pipeline.py"
    texto = fuente.read_text(encoding="utf-8")
    assert "modelo.entrenar(" in texto.replace("_modelo.", "modelo."), (
        "el ETL ya no reentrena el modelo"
    )
    assert "modelo.guardar(" in texto.replace("_modelo.", "modelo."), (
        "el ETL entrena el modelo pero no lo guarda"
    )
