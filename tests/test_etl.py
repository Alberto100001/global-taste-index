"""Tests del ETL y de las métricas.

La mayoría no toca la red: arman DataFrames chicos a mano y verifican que la
métrica haga lo que dice su docstring. Los que sí salen a internet están
marcados con `@pytest.mark.red` y se saltean con `-m "not red"`.
"""
from __future__ import annotations

import datetime as dt
import json

import pandas as pd
import pytest

from src import config, metrics
from src.etl import match, pipeline
from src.etl.sources import netflix


# --------------------------------------------------------------------------- #
# Ayudas
# --------------------------------------------------------------------------- #
def _ranking(filas: list[tuple]) -> pd.DataFrame:
    """(semana, pais, iso2, categoria, puesto, titulo) -> DataFrame del ranking."""
    df = pd.DataFrame(
        filas, columns=["semana", "pais", "pais_iso2", "categoria", "puesto", "titulo"]
    )
    df["semana"] = pd.to_datetime(df["semana"])
    df["puesto"] = df["puesto"].astype("Int16")
    return df


def _top10(semana: str, pais: str, iso: str, titulos: list[str]) -> list[tuple]:
    return [
        (semana, pais, iso, "Films", i, t) for i, t in enumerate(titulos, start=1)
    ]


# --------------------------------------------------------------------------- #
# Normalización de títulos y cruce
# --------------------------------------------------------------------------- #
def test_normalizar_saca_acentos_y_puntuacion():
    assert match.normalizar("Amélie: ¡La Película!") == "amelie la pelicula"
    assert match.normalizar(None) == ""
    assert match.normalizar("   ") == ""


@pytest.mark.parametrize(
    "crudo, esperado",
    [
        ("Stranger Things: Season 4", "Stranger Things"),
        ("Dark: Temporada 2", "Dark"),
        ("The Witcher: Limited Series", "The Witcher"),
        ("Bro (Hindi)", "Bro"),
        ("Drishyam (Malayalam)", "Drishyam"),
        # No hay que tocar lo que no es una cola de temporada ni de idioma.
        ("Mission: Impossible", "Mission: Impossible"),
        ("Season of the Witch", "Season of the Witch"),
    ],
)
def test_el_titulo_de_busqueda_saca_la_cola(crudo, esperado):
    assert match.titulo_de_busqueda(crudo) == esperado


def test_un_titulo_corto_no_coincide_por_contencion():
    """"It" está contenido en media base de datos: no alcanza para cruzar."""
    candidato = {"title": "It Chapter Two", "original_title": "It Chapter Two"}
    assert match._coincide(candidato, "It", "movie") is False
    # Pero seis caracteres o más sí: TMDB suele agregar el subtítulo.
    largo = {"title": "Narnia: The Silver Chair", "original_title": ""}
    assert match._coincide(largo, "Narnia", "movie") is True


# --------------------------------------------------------------------------- #
# Lectura del TSV de Netflix
# --------------------------------------------------------------------------- #
def test_la_clave_de_titulo_soporta_peliculas_sin_temporada():
    """Las películas vienen con temporada nula, que pandas deja en NaN.

    `temporada or ""` no lo atrapa: NaN es un float y además es verdadero.
    """
    assert netflix._clave_titulo("Bad Day", None) == "bad day||"
    assert netflix._clave_titulo("Bad Day", float("nan")) == "bad day||"
    assert netflix._clave_titulo("Dark", "Dark: Season 2") == "dark||dark: season 2"


def test_los_nulos_de_netflix_se_leen_como_nulos():
    assert netflix._limpiar("N/A") is None
    assert netflix._limpiar("  ") is None
    assert netflix._limpiar(" Bad Day ") == "Bad Day"


# --------------------------------------------------------------------------- #
# Alcance e índice de gusto local
# --------------------------------------------------------------------------- #
def test_el_alcance_se_divide_por_los_paises_con_datos_esa_semana():
    """Netflix sumó países con el tiempo: dividir siempre por 94 inventaría
    una caída que nunca pasó."""
    filas = (
        _top10("2021-07-04", "Argentina", "AR", ["A"] + [f"x{i}" for i in range(9)])
        + _top10("2021-07-04", "Spain", "ES", ["A"] + [f"y{i}" for i in range(9)])
        + _top10("2026-12-13", "Argentina", "AR", ["A"] + [f"x{i}" for i in range(9)])
        + _top10("2026-12-13", "Spain", "ES", ["A"] + [f"y{i}" for i in range(9)])
        + _top10("2026-12-13", "Japan", "JP", ["B"] + [f"z{i}" for i in range(9)])
    )
    alc = metrics.alcance_por_titulo(_ranking(filas))
    primera = alc[(alc.semana == "2021-07-04") & (alc.titulo == "A")].iloc[0]
    ultima = alc[(alc.semana == "2026-12-13") & (alc.titulo == "A")].iloc[0]
    assert primera.alcance == 1.0      # 2 de 2 países con datos
    assert ultima.alcance == pytest.approx(2 / 3)   # 2 de 3


def test_un_pais_que_ve_lo_mismo_que_todos_da_indice_cero():
    comunes = [f"t{i}" for i in range(10)]
    filas = (
        _top10("2026-12-13", "Argentina", "AR", comunes)
        + _top10("2026-12-13", "Spain", "ES", comunes)
    )
    idx = metrics.indice_gusto_local(_ranking(filas))
    assert idx["indice_local"].max() == pytest.approx(0.0)


def test_un_pais_que_no_comparte_nada_da_indice_alto():
    filas = (
        _top10("2026-12-13", "Argentina", "AR", [f"a{i}" for i in range(10)])
        + _top10("2026-12-13", "Spain", "ES", [f"e{i}" for i in range(10)])
        + _top10("2026-12-13", "Japan", "JP", [f"j{i}" for i in range(10)])
    )
    idx = metrics.indice_gusto_local(_ranking(filas))
    # Cada título aparece en 1 de 3 países: alcance 1/3, índice 2/3.
    assert idx["indice_local"].min() == pytest.approx(2 / 3)


def test_el_puesto_uno_pesa_mas_que_el_diez():
    """Dos países comparten un título. Si lo tienen en puestos distintos, el
    que lo puso primero tiene que quedar más cerca del gusto global."""
    # Los nueve restantes tienen que ser distintos en cada país: si fueran los
    # mismos, todo tendría alcance 1 y los dos índices darían cero.
    filas = (
        # Argentina pone el título compartido primero.
        _top10("2026-12-13", "Argentina", "AR",
               ["COMPARTIDO"] + [f"a{i}" for i in range(9)])
        # España lo pone último.
        + _top10("2026-12-13", "Spain", "ES",
                 [f"e{i}" for i in range(9)] + ["COMPARTIDO"])
    )
    idx = metrics.indice_gusto_local(_ranking(filas)).set_index("pais")
    assert idx.loc["Argentina", "indice_local"] < idx.loc["Spain", "indice_local"]


def test_un_pais_con_pocas_semanas_no_entra_al_ranking_comparativo():
    """El promedio de tres puntos no mide un gusto, mide ruido."""
    filas = []
    for s in range(config.SENAL_MIN_SEMANAS_PAIS + 2):
        semana = f"2026-{(s % 12) + 1:02d}-0{(s % 7) + 1}"
        filas += _top10(semana, "Argentina", "AR", [f"t{i}" for i in range(10)])
    filas += _top10("2026-12-13", "Efimero", "XX", [f"t{i}" for i in range(10)])
    out = metrics.ranking_paises_por_gusto(_ranking(filas))
    assert "Argentina" in set(out["pais"])
    assert "Efimero" not in set(out["pais"])


def test_las_metricas_aguantan_un_ranking_vacio():
    """Filtrar hasta dejar cero filas es algo que el usuario va a hacer."""
    vacio = _ranking([])
    assert metrics.alcance_por_titulo(vacio).empty
    assert metrics.indice_gusto_local(vacio).empty
    assert metrics.ranking_paises_por_gusto(vacio).empty
    assert metrics.permanencia(vacio).empty
    assert metrics.cobertura_enriquecimiento(vacio, pd.DataFrame()) == 0.0


# --------------------------------------------------------------------------- #
# Cuota local
# --------------------------------------------------------------------------- #
def test_la_cuota_local_cuenta_el_contenido_del_propio_pais():
    filas = _top10("2026-12-13", "Japan", "JP", [f"t{i}" for i in range(10)])
    titulos = pd.DataFrame(
        {
            "titulo": [f"t{i}" for i in range(10)],
            "categoria": ["Films"] * 10,
            "pais_origen": ["JP"] * 6 + ["US"] * 4,
        }
    )
    out = metrics.cuota_local(_ranking(filas), titulos)
    assert out.loc[out.pais == "Japan", "cuota_local"].iloc[0] == pytest.approx(60.0)


def test_la_cuota_local_sin_cruce_no_inventa_un_cero():
    """Sin TMDB no hay país de origen. Devolver 0% diría que no hay contenido
    local, que es una afirmación; devolver vacío dice que no se sabe."""
    filas = _top10("2026-12-13", "Japan", "JP", [f"t{i}" for i in range(10)])
    assert metrics.cuota_local(_ranking(filas), pd.DataFrame()).empty


# --------------------------------------------------------------------------- #
# Formato por idioma
# --------------------------------------------------------------------------- #
def test_los_numeros_respetan_la_convencion_del_idioma():
    assert metrics.fmt_entero(1234567, "es") == "1.234.567"
    assert metrics.fmt_entero(1234567, "en") == "1,234,567"
    assert metrics.fmt_pct(12.345, 1, "es") == "12,3%"
    assert metrics.fmt_pct(12.345, 1, "en") == "12.3%"
    assert metrics.fmt_compacto(40_400_000, "es") == "40,4 M"
    # "MM" y "mil" son abreviaturas castellanas; en inglés son "B" y "K". Este
    # test afirmaba lo contrario y así dejaba pasar la fuga de idioma en la
    # cifra más grande del tablero, que son las horas vistas.
    assert metrics.fmt_compacto(199_852_920_000, "es") == "199,9 MM"
    assert metrics.fmt_compacto(199_852_920_000, "en") == "199.9B"
    assert metrics.fmt_compacto(2_500, "es") == "2,5 mil"
    assert metrics.fmt_compacto(2_500, "en") == "2.5K"


def test_un_nulo_no_se_imprime_como_cero():
    for f in (metrics.fmt_entero, metrics.fmt_compacto):
        assert f(None) == "—"
        assert f(pd.NA) == "—"


# --------------------------------------------------------------------------- #
# Manifest y candado (lecciones del proyecto anterior)
# --------------------------------------------------------------------------- #
def test_el_manifest_se_escribe_entero_o_no_se_escribe(tmp_path):
    destino = tmp_path / "manifest.json"
    pipeline._escribir_json(destino, {"pasos": {str(i): i for i in range(200)}})
    pipeline._escribir_json(destino, {"pasos": {}})
    assert json.loads(destino.read_text(encoding="utf-8")) == {"pasos": {}}
    assert not list(tmp_path.glob("*.tmp")), "quedó el temporal"


def test_el_candado_impide_dos_etl_a_la_vez(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    with pipeline._candado():
        with pytest.raises(pipeline.ETLEnCurso):
            with pipeline._candado():
                pass
    with pipeline._candado():
        pass  # al salir se libera


def test_un_candado_viejo_no_bloquea_para_siempre(tmp_path, monkeypatch):
    import os
    import time

    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    candado = tmp_path / ".etl.lock"
    candado.write_text("pid 999 · ayer", encoding="utf-8")
    viejo = time.time() - 7200
    os.utime(candado, (viejo, viejo))
    with pipeline._candado():
        pass


# --------------------------------------------------------------------------- #
# Los parquet reales, si están
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    not config.RANKING_PARQUET.exists(), reason="todavía no se corrió el ETL"
)
def test_el_parquet_real_tiene_la_forma_esperada():
    df = pd.read_parquet(config.RANKING_PARQUET)
    assert {"semana", "pais", "pais_iso2", "categoria", "puesto", "titulo"} <= set(df)
    assert df["puesto"].between(1, 10).all(), "el Top 10 no puede tener un puesto 11"
    assert df["semana"].max().date() <= dt.date.today()
    assert not df["titulo"].isna().any()


# --------------------------------------------------------------------------- #
# Idioma: lo que se rompió en el proyecto anterior
# --------------------------------------------------------------------------- #
def test_los_94_paises_tienen_nombre_en_castellano():
    """El tablero mostraba "United Arab Emirates" al lado de "Japón".

    Netflix publica 94 países y `PAIS_ES` tiene que cubrirlos a todos, no a los
    que uno se acuerda. Si el parquet todavía no existe, el test no aplica.
    """
    from src import config
    from src.i18n import PAIS_ES

    if not config.RANKING_PARQUET.exists():
        pytest.skip("todavía no corrió el ETL")
    paises = set(pd.read_parquet(config.RANKING_PARQUET, columns=["pais"])["pais"])
    faltan = sorted(p for p in paises if p not in PAIS_ES)
    assert not faltan, f"sin traducir: {faltan}"


def test_las_dos_tablas_de_texto_tienen_las_mismas_claves():
    from src.i18n import TEXTOS

    es, en = set(TEXTOS["es"]), set(TEXTOS["en"])
    assert es == en, f"desbalance: {es ^ en}"


def test_ningun_texto_quedo_sin_traducir():
    """Una clave idéntica en los dos idiomas casi siempre es un olvido.

    Las excepciones son reales y se listan: nombres propios y siglas que no se
    traducen. Cualquier otra coincidencia es un texto que quedó en castellano
    dentro del modo inglés.
    """
    from src.i18n import TEXTOS

    permitidas = {"draft", "cat_films", "eje_titulo", "eje_pais", "eje_semana",
                  "eje_genero", "proc_local"}
    iguales = {
        k for k, v in TEXTOS["es"].items()
        if TEXTOS["en"].get(k) == v and k not in permitidas
    }
    assert not iguales, f"sin traducir: {sorted(iguales)}"


# --------------------------------------------------------------------------- #
# Mesa de catálogo (round 4)
# --------------------------------------------------------------------------- #

def _ranking_de_juguete() -> pd.DataFrame:
    """Dos países, tres títulos, con un reparto desparejo a propósito.

    `local` sólo aparece en A; `global` aparece en los dos por igual; `tibio`
    aparece más en B. Así cada afirmación del test tiene un motivo visible en
    el dato y no hay que confiar en un número mágico.
    """
    filas = []
    for i in range(1, 11):
        filas.append(("A", "local", i, i))
        filas.append(("A", "global", i, i))
        filas.append(("B", "global", i, i))
    for i in range(1, 7):
        filas.append(("B", "tibio", i, i))
    for i in range(1, 3):
        filas.append(("A", "tibio", i, i))
    return pd.DataFrame(
        [
            {
                "pais": p,
                "clave": c,
                "titulo": c.capitalize(),
                "semana": pd.Timestamp("2026-01-05") + pd.Timedelta(weeks=w - 1),
                "semanas_en_top10": edad,
                "puesto": 1,
                "categoria": "Films",
            }
            for p, c, w, edad in filas
        ]
    )


def test_la_afinidad_separa_lo_local_de_lo_global():
    r = _ranking_de_juguete()
    a = metrics.afinidad_por_titulo(r, "A", piso_global=1, piso_local=1)
    por_titulo = dict(zip(a["clave"], a["afinidad"]))

    # `global` está repartido parejo entre los dos países: afinidad 1.
    assert por_titulo["global"] == pytest.approx(1.0)
    # `local` existe sólo en A: le toca el doble de lo esperable.
    assert por_titulo["local"] == pytest.approx(2.0)
    # `tibio` está sobre todo en B, así que en A rinde de menos.
    assert por_titulo["tibio"] < 1.0


def test_el_piso_de_la_afinidad_saca_los_titulos_sin_respaldo():
    """Un título con dos apariciones da un múltiplo enorme y vacío."""
    r = _ranking_de_juguete()
    con_piso = metrics.afinidad_por_titulo(r, "A", piso_global=5, piso_local=5)
    assert "tibio" not in set(con_piso["clave"])
    assert "local" in set(con_piso["clave"])


def test_el_solapamiento_es_simetrico_y_se_lee_como_porcentaje():
    r = _ranking_de_juguete()
    de_a = metrics.mercados_gemelos(r, "A")
    de_b = metrics.mercados_gemelos(r, "B")
    v_ab = float(de_a[de_a["pais"] == "B"].iloc[0]["solapamiento"])
    v_ba = float(de_b[de_b["pais"] == "A"].iloc[0]["solapamiento"])
    assert v_ab == pytest.approx(v_ba)
    # A tiene {local, global, tibio}, B tiene {global, tibio}: 2 de 3.
    assert v_ab == pytest.approx(200 / 3, abs=0.01)
    assert 0 <= v_ab <= 100


def test_la_curva_de_vida_arranca_en_cien_y_no_sube():
    r = _ranking_de_juguete()
    c = metrics.curva_de_vida(r)
    assert float(c.iloc[0]["supervivencia"]) == pytest.approx(100.0)
    assert int(c.iloc[0]["semana_de_vida"]) == 1
    # La supervivencia es una cuenta de títulos vivos: no puede crecer.
    valores = list(c["supervivencia"])
    assert valores == sorted(valores, reverse=True)


def test_las_metricas_nuevas_no_rompen_con_una_tabla_vacia():
    """Un filtro puede dejar el ranking en cero y la página no debe caerse."""
    vacio = pd.DataFrame(
        columns=["pais", "clave", "titulo", "semana", "semanas_en_top10",
                 "puesto", "categoria"]
    )
    assert metrics.afinidad_por_titulo(vacio, "A").empty
    assert metrics.mercados_gemelos(vacio, "A").empty
    assert metrics.curva_de_vida(vacio).empty
    # Y con un país que no existe en el dato.
    r = _ranking_de_juguete()
    assert metrics.afinidad_por_titulo(r, "Narnia").empty
    assert metrics.mercados_gemelos(r, "Narnia").empty
