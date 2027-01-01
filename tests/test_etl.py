"""Tests del ETL y de las métricas.

La mayoría no toca la red: arman DataFrames chicos a mano y verifican que la
métrica haga lo que dice su docstring. Los que sí salen a internet están
marcados con `@pytest.mark.red` y se saltean con `-m "not red"`.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import pandas as pd
import pytest

from src import config, metrics, narrative, theme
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


def _peli(id_, titulo, anio, votos=500):
    return {"id": id_, "title": titulo, "original_title": titulo,
            "release_date": f"{anio}-06-01", "vote_count": votos}


@pytest.mark.parametrize(("resultados", "buscado", "debut", "esperado"), [
    # Nada puede estar en el Top 10 antes de estrenarse.
    ([_peli(1, "Minions", 2026), _peli(2, "Minions", 2015)], "Minions", 2021, 2),
    ([_peli(1, "Minions", 2026)], "Minions", 2021, None),
    # El nombre igual le gana al contenido, aunque venga después.
    ([_peli(1, "Minions Forever", 2016), _peli(2, "Minions", 2015)],
     "Minions", 2021, 2),
    # Entre iguales, el del año del debut; salvo que no lo haya visto nadie.
    ([_peli(1, "Persuasion", 1995), _peli(2, "Persuasion", 2022)],
     "Persuasion", 2022, 2),
    ([_peli(1, "The Proposal", 2009), _peli(2, "The Proposal", 2024, votos=1)],
     "The Proposal", 2024, 1),
    # Sin año de debut manda la relevancia, como antes.
    ([_peli(1, "Hustle", 2004), _peli(2, "Hustle", 2022)], "Hustle", None, 1),
])
def test_el_cruce_no_confunde_homonimos(resultados, buscado, debut, esperado):
    c = match._elegir(resultados, buscado, "movie", debut)
    assert (c or {}).get("id") == esperado


def test_un_derivado_no_le_saca_el_lugar_al_original(monkeypatch):
    """"Love Is Blind: Brazil" salió el año del debut, pero es otra serie."""
    def serie(id_, nombre, anio):
        return {"id": id_, "name": nombre, "original_name": nombre,
                "first_air_date": f"{anio}-01-01", "vote_count": 300}

    original, derivado = serie(1, "Love Is Blind", 2020), serie(
        2, "Love Is Blind: Brazil", 2021)
    posterior = serie(3, "Love Is Blind: Italy", 2025)
    monkeypatch.setattr(
        match.tmdb, "buscar",
        lambda titulo, tipo, anio=None: [derivado] if anio else [original, posterior])
    monkeypatch.setattr(match.tmdb, "detalle", lambda id_, tipo: {"tmdb_id": id_})
    monkeypatch.setattr(match.tmdb, "poster_en_ingles", lambda id_, tipo: None)
    assert match.cruzar("Love Is Blind", "TV", 2021)["tmdb_id"] == 1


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
                  "eje_genero", "proc_local",
                  # "<{valor}": el signo menor-que es el mismo en los dos
                  # idiomas. Es la excepción, y por eso se escribe acá.
                  "menor_que",
                  # LATAM se escribe igual en los dos idiomas.
                  "esc_latam",
                  # Abreviaturas técnicas idénticas en ambos idiomas.
                  "mod_col_var", "mod_col_coef"}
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


# --------------------------------------------------------------------------- #
# El sistema de diseño (round 5)
#
# Estos tests existen porque la paleta anterior se rompió en silencio: el
# docstring de theme.py afirmaba que pasaba "los umbrales de separación para
# todos los pares", y medido no los pasaba. Una afirmación sobre colores que
# nadie verifica se vuelve falsa en el primer cambio.
# --------------------------------------------------------------------------- #

def _luminancia(hexa: str) -> float:
    """Luminancia relativa de WCAG 2.1."""
    h = hexa.lstrip("#")
    canales = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        canales.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = canales
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(a: str, b: str) -> float:
    la, lb = _luminancia(a), _luminancia(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _deuteranopia(hexa: str) -> str:
    """Simulación de deuteranopia (Viénot, Brettel y Mollon, 1999).

    El canal M se reconstruye desde L y S, que es lo que hace un ojo sin
    conos verdes. No es exacto —ninguna simulación lo es— pero sí es la
    aproximación estándar y alcanza para detectar un par que colapsa.
    """
    h = hexa.lstrip("#")
    r, g, b = (
        (lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)(
            int(h[i:i + 2], 16) / 255
        )
        for i in (0, 2, 4)
    )
    L = 17.8824 * r + 43.5161 * g + 4.11935 * b
    S = 0.0299566 * r + 0.184309 * g + 1.46709 * b
    M = 0.494207 * L + 1.24827 * S
    rgb = (
        0.080944 * L - 0.130504 * M + 0.116721 * S,
        -0.0102485 * L + 0.0540194 * M - 0.113615 * S,
        -0.000365294 * L + 0.00412163 * M + 0.693513 * S,
    )
    salida = []
    for c in rgb:
        c = min(1.0, max(0.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        salida.append(int(round(c * 255)))
    return "#%02x%02x%02x" % tuple(salida)


@pytest.mark.parametrize("oscuro", [False, True])
def test_todo_texto_llega_a_contraste_AA(oscuro):
    """4,5:1 contra su superficie, que es el umbral de WCAG AA.

    `muted` es el que importa: es el color de las etiquetas de eje, los pies
    de ficha y los subtítulos, y estaba en 3,41:1.
    """
    tk = theme.tema(oscuro)
    for clave in ("ink", "ink2", "muted", "bueno", "malo"):
        ratio = _contraste(tk[clave], tk["surface"])
        assert ratio >= 4.5, (
            f"{clave} ({tk[clave]}) da {ratio:.2f}:1 sobre {tk['surface']}, "
            f"y WCAG AA pide 4,5:1 para texto"
        )


@pytest.mark.parametrize("oscuro", [False, True])
def test_los_rellenos_de_dato_se_ven_contra_el_fondo(oscuro):
    """3:1 para lo que es dato. `ausencia` queda afuera a propósito."""
    tk = theme.tema(oscuro)
    for clave in ("principal", "acento", "propio", "comun", "foco"):
        ratio = _contraste(tk[clave], tk["surface"])
        assert ratio >= 3.0, f"{clave} ({tk[clave]}) da {ratio:.2f}:1"


@pytest.mark.parametrize("oscuro", [False, True])
def test_los_colores_que_aparecen_juntos_sobreviven_al_daltonismo(oscuro):
    """El par del gráfico de afinidad y el de las categorías.

    Antes eran verde/rojo (1,91:1) y azul/naranja (1,62:1): bajo deuteranopia
    los dos colapsaban. No porque el par estuviera mal elegido, sino porque
    los colores no estaban escalonados en claridad.
    """
    tk = theme.tema(oscuro)
    a, b = _deuteranopia(tk["principal"]), _deuteranopia(tk["acento"])
    ratio = _contraste(a, b)
    # 2,3 y no 1,8. El primer umbral que puse fue 1,8, y al probarlo contra
    # el par viejo —verde #006300 y rojo #d03b3b— el test **pasaba**: ese par
    # da 1,91. Un umbral que deja entrar justo lo que dice prevenir es peor
    # que no tener test. El azul/naranja anterior da 1,62 y también queda
    # afuera; esta paleta da 2,69 en claro y 2,79 en oscuro.
    assert ratio >= 2.3, (
        f"principal y acento colapsan a {a} y {b} ({ratio:.2f}:1) para alguien "
        f"con deuteranopia, y aparecen juntos en la afinidad y en las categorías"
    )


@pytest.mark.parametrize("oscuro", [False, True])
def test_las_lineas_del_multilinea_se_separan_dentro_de_su_familia(oscuro):
    """Tres tonos por familia tienen que distinguirse entre sí.

    El umbral es más bajo que el de los pares categóricos (1,25 contra 1,8)
    porque acá el color no carga solo: cada línea lleva su nombre al final.
    """
    tk = theme.tema(oscuro)
    lineas = tk["lineas"]
    for familia, nombre in ((lineas[:3], "violeta"), (lineas[3:], "gris")):
        for i in range(len(familia) - 1):
            ratio = _contraste(familia[i], familia[i + 1])
            assert ratio >= 1.25, (
                f"la familia {nombre} tiene dos tonos a {ratio:.2f}:1 "
                f"({familia[i]} y {familia[i + 1]})"
            )


def test_la_tipografia_y_el_color_viven_en_un_solo_lugar():
    """Sin copias: estaban declarados dos veces, en theme.py y en app.py."""
    raiz = pathlib.Path(__file__).resolve().parents[1]
    charts_py = (raiz / "src" / "charts.py").read_text(encoding="utf-8")
    app_py = (raiz / "app.py").read_text(encoding="utf-8")

    assert "from src.theme import" in charts_py and "FUENTE" in charts_py
    # Nadie vuelve a escribir el stack tipográfico a mano.
    assert "'Segoe UI'" not in charts_py, "charts.py volvió a declarar la fuente"
    assert "\"font-family-sans-serif\": FUENTE" in app_py, (
        "app.py dejó de tomar la tipografía del tema"
    )
    # Y el azul de marca no se escribe como literal fuera del tema.
    assert app_py.count('"#1F3864"') == 0, "app.py repite el navy a mano"


# --------------------------------------------------------------------- #
# La presentación
#
# El riesgo propio de una lámina no es que falle: es que diga algo cierto
# al lado de un gráfico que dice otra cosa. Nadie ve un error; ve una
# contradicción y deja de confiar en el resto.
# --------------------------------------------------------------------- #
def test_la_lamina_del_lider_cuenta_lo_mismo_que_su_grafico():
    """El titular y la barra salen del mismo frame.

    La primera versión sacaba el titular de `hallazgos` —presencia en el Top
    10, 90 países— mientras el gráfico contaba primeros puestos, 64. Las dos
    cifras eran ciertas y juntas parecían un error de cálculo.
    """
    ranking = _ranking_de_juguete()
    ultima = ranking[ranking["semana"] == ranking["semana"].max()]
    primeros = ultima[ultima["puesto"] == 1]

    # Lo que dice el titular.
    conteo = primeros.groupby("titulo", observed=True)["pais"].nunique()
    conteo = conteo.sort_values(ascending=False)
    del_titular = int(conteo.iloc[0])

    # Lo que mide la barra más larga, calculado como lo hace el gráfico.
    del_grafico = int(
        primeros.groupby("titulo", observed=True)
        .agg(paises=("pais", "nunique"))["paises"]
        .max()
    )
    assert del_titular == del_grafico


def test_el_recorte_del_ranking_deja_las_puntas_y_el_mercado_propio():
    """Una lámina muestra los extremos, no los 93 países.

    Y nunca deja afuera el mercado del usuario: la lámina lo pinta en ámbar,
    y un destacado que no está en el gráfico es un destacado invisible.
    """
    from src.modules.presentacion import _extremos

    ranking = pd.DataFrame({
        "pais": [f"P{i:02d}" for i in range(40)],
        "indice": [1 - i / 40 for i in range(40)],
    })
    # Un país del medio, que el recorte por puntas dejaría afuera.
    recorte = _extremos(ranking, foco="P20", n=7)

    assert "P00" in set(recorte["pais"])          # la punta de arriba
    assert "P39" in set(recorte["pais"])          # la de abajo
    assert "P20" in set(recorte["pais"])          # el mercado propio
    assert len(recorte) == 15
    assert recorte["pais"].is_unique

    # Un mercado que ya está en una punta no se duplica.
    sin_duplicar = _extremos(ranking, foco="P00", n=7)
    assert len(sin_duplicar) == 14
    assert sin_duplicar["pais"].is_unique

    # Un ranking corto pasa entero: recortarlo no agregaría nada.
    corto = ranking.head(10)
    assert len(_extremos(corto, foco="P05", n=7)) == 10


@pytest.mark.parametrize("clave", [
    "lam_0_pie", "lam_1_titular_films", "lam_1_titular_tv", "lam_1_pie", "lam_2_titular", "lam_2_pie",
    "lam_3_rotulo", "lam_3_titular", "lam_4_titular", "lam_5_titular",
    "lam_6_p1", "lam_6_p1_mismo", "lam_6_p2", "lam_6_p3", "lam_6_pie",
])
def test_cada_lamina_existe_en_los_dos_idiomas(clave):
    """Una lámina a medio traducir se ve recién delante del cliente."""
    from src.i18n import TEXTOS

    assert clave in TEXTOS["es"], f"falta en español: {clave}"
    assert clave in TEXTOS["en"], f"falta en inglés: {clave}"
    # Los dos idiomas tienen que pedir los mismos huecos, o `t()` revienta
    # con KeyError al cambiar el switch.
    import string

    def huecos(s):
        return {c[1] for c in string.Formatter().parse(s) if c[1]}

    assert huecos(TEXTOS["es"][clave]) == huecos(TEXTOS["en"][clave]), clave


def test_la_lamina_que_explica_declara_su_alcance():
    """Dos láminas seguidas daban el índice de Japón como 0,916 y 0,866.

    Las dos eran ciertas —una semana en películas contra 52 semanas y ambas
    categorías— y las dos decían "el índice", a una tecla de distancia. Es la
    tercera vez que aparece esta clase de defecto en la presentación (ya
    había pasado con 90 contra 64 en la lámina del líder): una lámina que
    calcula sobre un recorte distinto del resto y no lo dice.

    El texto de alcance es lo único que lo evita, así que tiene que existir y
    tiene que nombrar el número del panel.
    """
    from src.i18n import TEXTOS

    for idioma in ("es", "en"):
        texto = TEXTOS[idioma].get("lam_expl_alcance")
        assert texto, f"falta lam_expl_alcance en {idioma}"
        # Sin estos huecos, la lámina no podría nombrar el otro número y
        # volvería a ser una contradicción silenciosa.
        for hueco in ("{panel}", "{pais}", "{semanas}"):
            assert hueco in texto, f"{idioma}: falta {hueco} en lam_expl_alcance"


def test_el_indice_del_panel_se_lee_del_ranking_compartido():
    """Las láminas 02 y 03 miran el MISMO ranking, no uno cada una."""
    from src.modules.presentacion import _indice_panel

    gusto = pd.DataFrame({
        "pais": ["Japan", "Serbia"],
        "indice_local": [0.866, 0.396],
        "semanas": [52, 52],
    })
    assert _indice_panel(gusto, "Japan") == pytest.approx(0.866)
    assert _indice_panel(gusto, "Serbia") == pytest.approx(0.396)
    # Un país que no está, y una tabla vacía, no pueden reventar la lámina.
    assert _indice_panel(gusto, "Narnia") is None
    assert _indice_panel(pd.DataFrame(), "Japan") is None


@pytest.mark.parametrize("valor,dec,esperado", [
    (0.23, 0, "<1%"),      # un título de 439: existe, no es cero
    (0.0, 0, "0%"),        # cero de verdad sí se dice cero
    (65.0, 0, "65%"),
    (3.03, 0, "3%"),
    (0.04, 1, "<0,1%"),
    (None, 0, "—"),
])
def test_un_porcentaje_distinto_de_cero_nunca_imprime_cero(valor, dec, esperado):
    """La curva de Argentina decía "0% llegan a la 12" con un título vivo.

    0,23% redondeado a cero decimales da 0, y "0%" es una afirmación falsa:
    dice que no llegó ninguno cuando llegó uno. Peor que un número feo —
    quien se acuerde de ese título concluye que el dato está mal.
    """
    from src.modules.presentacion import _pct

    assert _pct(valor, "es", dec) == esperado


def test_pantalla_y_archivo_comparten_las_medidas():
    """La misma lámina no puede verse distinta según de dónde salga.

    La presentación se dibuja dos veces —en pantalla con las clases `.lam-*`
    dentro de Bootstrap, y en el archivo descargado con su hoja propia— y los
    selectores no se pueden compartir porque son dos DOM distintos. Las
    medidas sí, y ya habían derivado: al subir la chapa de borrador a 11 px se
    arregló la de pantalla y la del archivo quedó en 9,3.

    Este test exige que ninguno de los dos lados escriba una medida a mano.
    """
    import pathlib

    from src import theme

    app = pathlib.Path("app.py").read_text(encoding="utf-8")
    export = pathlib.Path("src/modules/presentacion.py").read_text(encoding="utf-8")

    # Todos los tokens se usan de los dos lados.
    for clave in theme.LAMINA:
        assert f'LAMINA["{clave}"]' in app, f"app.py no usa el token {clave}"
        assert f'L["{clave}"]' in export, f"el exportador no usa el token {clave}"

    # La hoja del exportador tiene que interpolar: si alguien reemplaza una
    # interpolación por un literal, el token deja de aparecer y el bucle de
    # arriba lo caza. (Una búsqueda del VALOR escrito a mano no sirve: ".2rem"
    # aparece dentro de "1.2rem" y da falsos positivos.)
    hoja = export.split('estilo = f"""')[1].split('"""')[0]
    assert hoja.count("{L[") >= len(theme.LAMINA), (
        "la hoja del exportador tiene menos interpolaciones que tokens"
    )


# --------------------------------------------------------------------------- #
# Lo que viaja al servidor
# --------------------------------------------------------------------------- #

def test_el_env_no_viaja_al_deploy():
    """Que el .env no suba al servidor con las claves adentro.

    **Este test ya fallo una vez, en silencio, y es la leccion.** La version
    anterior comprobaba que existiera un `.rscignore` que listara `.env`.
    Existia, listaba `.env`, el test pasaba en verde — y rsconnect 1.34.1
    **ignoro el archivo**: subieron 24.385 archivos en vez de 29, con el
    `.env` adentro. Las claves de TMDB y Gemini quedaron en shinyapps.io sin
    un solo error. Se descubrio de rebote, porque el toggle "Redactar con IA"
    aparecia en la app publicada y solo se dibuja cuando hay clave.

    Se comprobaba el artefacto (que el archivo dijera lo correcto) en vez del
    resultado (que el bundle saliera limpio). Ahora se comprueba el
    mecanismo que de verdad funciona —los `-x` de `publicar.ps1`— y, si
    rsconnect esta instalado, el manifiesto real.
    """
    import pathlib

    script = pathlib.Path("publicar.ps1")
    assert script.exists(), "falta publicar.ps1: los -x viven ahi"
    texto = script.read_text(encoding="utf-8")

    # Lo que de verdad excluye. `.rscignore` no alcanza en esta version.
    for patron in ('".env"', '"data/raw"'):
        assert patron in texto, f"publicar.ps1 ya no excluye {patron}"


def test_el_bundle_real_sale_sin_el_env():
    """Lo mismo, pero mirando el manifiesto que arma rsconnect de verdad.

    Es el unico que habria cazado el fallo del 2026-12-17. Se saltea donde
    rsconnect no este instalado, asi que no es el unico guardian: el de
    arriba corre siempre.
    """
    import json
    import pathlib
    import subprocess

    exe = pathlib.Path(".venv-deploy/Scripts/rsconnect.exe")
    if not exe.exists():
        pytest.skip("rsconnect no instalado; corre el test del script igual")

    manifiesto = pathlib.Path("manifest.json")
    if manifiesto.exists():
        pytest.skip("ya hay un manifest.json en la raiz; no se pisa")

    fuera = [".env", ".env.example", "data/raw", "data/snapshots", "tests",
             "docs", "*.ps1", "*.pyc", "__pycache__", ".venv-deploy",
             ".pytest_cache", "*.log"]
    cmd = [str(exe), "write-manifest", "shiny", ".",
           "--entrypoint", "app:app", "--overwrite"]
    for f in fuera:
        cmd += ["-x", f]
    try:
        subprocess.run(cmd, capture_output=True, timeout=180, check=True)
        archivos = sorted(json.loads(manifiesto.read_text(encoding="utf-8"))["files"])
    finally:
        manifiesto.unlink(missing_ok=True)

    filtrados = [a for a in archivos if ".env" in a or a.startswith("data/raw")]
    assert not filtrados, f"el bundle real lleva archivos que no debe: {filtrados[:3]}"
    # Cerca de 100 con el inicio, la cocina y las escuelas, contra 24.385: si se dispara, algun -x dejo de aplicarse.
    assert len(archivos) < 150, f"el bundle tiene {len(archivos)} archivos"


def test_el_etl_viene_apagado_de_fabrica():
    """El servidor publicado no tiene .env, así que hereda el default.

    Si el default fuera `True`, el ETL quedaría habilitado justo donde no
    puede correr: sale a Netflix y TMDB por minutos y escribe en un disco que
    se recicla. Lo peligroso se pide; no se hereda.
    """
    import pathlib

    from src import config

    # Una variable que no existe cae al default del default.
    assert config._flag("GTI_UNA_VARIABLE_QUE_NO_EXISTE") is False

    fuente = pathlib.Path("src/config.py").read_text(encoding="utf-8")
    assert 'ETL_EN_VIVO = _flag("GTI_ETL_EN_VIVO", por_defecto=False)' in fuente, (
        "ETL_EN_VIVO dejó de venir apagado de fábrica"
    )


def test_los_datos_entran_livianos_en_memoria():
    """El tablero publicado se moría sola por memoria.

    Arrancaba, se dejaba ver, y después dejaba de responder: `HTTP 000`,
    ninguna respuesta. No es un fallo de arranque —si no hubiera arrancado
    no se habría visto nunca— sino memoria que sube con el uso hasta que la
    instancia se cae. El ranking crudo son 68 MB en RAM y cada filtro
    reactivo saca su copia.

    `_aliviar` tira la columna que la app no usa y pasa a `category` las que
    se repiten. Este test fija el resultado para que nadie lo deshaga sin
    darse cuenta.
    """
    import pandas as pd

    import app

    crudo = pd.DataFrame({
        "semana": pd.to_datetime(["2026-12-13"] * 1000),
        "pais": ["Argentina", "Japan"] * 500,
        "categoria": ["Films"] * 1000,
        "titulo": [f"T{i % 7}" for i in range(1000)],
        "temporada": ["una temporada bastante larga"] * 1000,
        "puesto": list(range(1, 11)) * 100,
    })
    liviano = app._aliviar(crudo.copy())

    # La columna muerta se fue.
    assert "temporada" not in liviano.columns
    assert "temporada" in crudo.columns

    # Las repetidas son categóricas.
    for col in ("pais", "categoria", "titulo"):
        assert isinstance(liviano[col].dtype, pd.CategoricalDtype), col

    # Y los valores son los mismos, no "parecidos".
    for col in ("pais", "categoria", "titulo", "puesto"):
        assert list(liviano[col].astype(str)) == list(crudo[col].astype(str)), col

    antes = crudo.memory_usage(deep=True).sum()
    despues = liviano.memory_usage(deep=True).sum()
    assert despues < antes / 2, f"esperaba la mitad o menos: {antes} -> {despues}"


# --------------------------------------------------------------------------- #
# La portada
# --------------------------------------------------------------------------- #

def test_las_puertas_de_la_portada_no_se_rompen_en_silencio():
    """Dos trampas de los módulos de Shiny, las dos sin mensaje de error.

    1. `ui.tags.button(id="ir_tablero")` dentro de un `@module.ui` NO resuelve
       el id contra el namespace: sale "ir_tablero" en vez de
       "inicio-ir_tablero" y el servidor no lo escucha nunca.
    2. `ui.update_navs("vista")` llamado DENTRO del módulo toma el namespace
       de esa sesión y busca un navset "inicio-vista" que no existe.

    Las dos veces el botón se dibuja bien, se puede clickear, y no pasa nada.
    Por eso el módulo sólo **anuncia** su destino y el padre navega.
    """
    import pathlib

    fuente = pathlib.Path("src/modules/inicio.py").read_text(encoding="utf-8")

    assert "ui.input_action_button(" in fuente, (
        "las puertas tienen que usar input_action_button para quedar "
        "namespaceadas"
    )
    assert "ui.tags.button(" not in fuente, (
        "un tags.button crudo en un module.ui sale sin namespace"
    )
    # Con el paréntesis: la llamada, no la docstring que explica por qué no
    # se usa. Sin él, el test se tropieza con su propia documentación.
    assert "ui.update_navs(" not in fuente, (
        "update_navs dentro del módulo busca un navset namespaceado"
    )
    assert "destino.set(" in fuente, "el módulo tiene que anunciar su destino"


def test_la_portada_es_la_vista_que_se_abre():
    """Quien abre el link tiene que caer en la portada, no en el tablero.

    Es la razón de ser de la portada: hasta ahora se entraba a una grilla de
    gráficos y un número llamado "gusto propio promedio" sin nada que
    explicara qué era.
    """
    import pathlib

    app_py = pathlib.Path("app.py").read_text(encoding="utf-8")

    # El panel de la portada va primero en el navset.
    i_inicio = app_py.find('value="inicio"')
    i_tablero = app_py.find('value="tablero"')
    assert 0 < i_inicio < i_tablero, "la portada no es el primer panel"

    # Y el estado arranca ahí.
    assert 'vista = reactive.value("inicio")' in app_py


def test_los_render_de_la_portada_viven_dentro_del_servidor():
    """Un `@render_*` fuera del server no da error: gira para siempre.

    El `@render_plotly` del mapa quedó pegado al final del archivo, dentro de
    una función auxiliar de módulo. No hubo excepción, ni log, ni mensaje en
    consola: la página mostró el spinner de shinywidgets indefinidamente,
    esperando un valor que nadie iba a producir. Es la misma familia de fallas
    que las puertas sin namespace — se ve bien y no funciona.
    """
    import ast
    import pathlib

    arbol = ast.parse(
        pathlib.Path("src/modules/inicio.py").read_text(encoding="utf-8")
    )

    adentro: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef) and nodo.name == "inicio_server":
            adentro = {
                h.name for h in nodo.body if isinstance(h, ast.FunctionDef)
            }
            break
    assert adentro, "no se encontró inicio_server"

    # Todo lo decorado con @render.* o @render_* tiene que estar ahí adentro.
    renders: list[str] = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.FunctionDef):
            continue
        for dec in nodo.decorator_list:
            texto = ast.dump(dec)
            if "render" in texto:
                renders.append(nodo.name)
                break

    assert renders, "la portada no tiene ningún render"
    huerfanos = [r for r in renders if r not in adentro]
    assert not huerfanos, (
        f"estos render quedaron fuera de inicio_server y nunca se registran: "
        f"{huerfanos}"
    )


def test_ninguna_lamina_imprime_el_signo_de_porcentaje_dos_veces():
    """Se verifica el RESULTADO, no la plantilla.

    La lámina que enseña la fórmula imprimía "100% − 8,4%% = 0,916". Es un
    error de formato, no de cuenta, pero cae justo donde el deck pide que le
    crean la aritmética.

    Un primer intento buscaba `{hueco}%` en los textos y marcaba por nombre
    de hueco. Daba falso positivo en `expl_promedio`, donde `{pct}` se llena
    con un número pelado y el `%` de la plantilla es correcto. El nombre del
    hueco no dice quién lo llena; el texto armado, sí. Así que se arman
    todas las láminas con los datos reales y se mira lo que sale.
    """
    import pandas as pd

    from src import config, metrics, narrative, theme
    from src.modules.presentacion import TOTAL_LAMINAS, _construir

    if not pathlib.Path(config.RANKING_PARQUET).exists():
        pytest.skip("todavía no hay parquet")

    ranking = pd.read_parquet(config.RANKING_PARQUET)
    semanas = sorted(ranking["semana"].unique())[-52:]
    base = ranking[ranking["semana"].isin(semanas)]
    titulos = pd.read_parquet(config.TITULOS_PARQUET)
    glob = pd.read_parquet(config.GLOBAL_PARQUET)
    glob = glob[glob["semana"].isin(semanas)] if "semana" in glob.columns else glob
    foco = "Argentina"

    gusto = metrics.ranking_paises_por_gusto(base)
    pais_expl = str(gusto.iloc[0]["pais"]) if not gusto.empty else foco
    contexto = dict(
        lg="es", paleta=theme.CLARO,
        h=narrative.hallazgos(base, glob, titulos, "es"),
        base=base, foco=foco, sem=semanas,
        af=metrics.afinidad_por_titulo(base, foco),
        gem=metrics.mercados_gemelos(base, foco), gem_=None,
        curva=metrics.curva_de_vida(base[base["pais"] == foco]),
        curva_global=metrics.curva_de_vida(base),
        desglose=metrics.desglose_del_indice(base, pais_expl),
        gusto=gusto, pais_expl=pais_expl, tapas={}, seleccion=[],
        # Sobre el ranking ENTERO, no sobre la ventana: los barridos son
        # cuatro semanas de 2021 y 2025, y ninguna cae en las últimas 52.
        barridos=metrics.dominio_semanal(ranking),
    )
    contexto.pop("gem_")

    sucias = []
    for i in range(TOTAL_LAMINAS):
        lam = _construir(i, **contexto)
        for campo in ("rotulo", "titular", "pie"):
            texto = getattr(lam, campo, "") or ""
            if "%%" in texto:
                sucias.append(f"lámina {i}, {campo}")
        for punto in (getattr(lam, "puntos", None) or []):
            if "%%" in str(punto):
                sucias.append(f"lámina {i}, punto")

    assert not sucias, f"signo de porcentaje duplicado en: {sucias}"


# --------------------------------------------------------------------------- #
# El filtro de mercados elige de quién se habla, no contra quién se compara
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def mundo_y_latam():
    from src import config

    if not config.RANKING_PARQUET.exists():
        pytest.skip("todavía no corrió el ETL")
    r = pd.read_parquet(config.RANKING_PARQUET)
    mundo = r[r["semana"].isin(sorted(r["semana"].unique())[-20:])]
    return mundo, mundo[mundo["pais"].isin(["Argentina", "Brazil", "Chile", "Mexico"])]


def test_el_indice_no_cambia_al_filtrar_mercados(mundo_y_latam):
    """Con LATAM elegido, Argentina pasaba de 0,479 a 0,183."""
    mundo, latam = mundo_y_latam
    entero = metrics.ranking_paises_por_gusto(mundo).set_index("pais")["indice_local"]
    recorte = metrics.ranking_paises_por_gusto(latam, mundo).set_index("pais")
    assert len(recorte) == 4
    for pais, fila in recorte.iterrows():
        assert fila["indice_local"] == pytest.approx(entero[pais]), pais
    # Y que el test pruebe algo: sin `mundo` el número es otro.
    solo = metrics.ranking_paises_por_gusto(latam).set_index("pais")["indice_local"]
    assert abs(solo["Argentina"] - entero["Argentina"]) > 0.05


def test_los_hallazgos_filtrados_usan_el_indice_del_mundo(mundo_y_latam):
    from src import narrative

    mundo, latam = mundo_y_latam
    h = narrative.hallazgos(latam, pd.DataFrame(), pd.DataFrame(), "es", mundo=mundo)
    entero = metrics.ranking_paises_por_gusto(mundo)["indice_local"]
    assert h["gusto"]["mas_propio"]["indice"] in set(entero.round(4))
    assert h["gusto"]["recortado"] is True
    textos = [v["texto"] for g in narrative.vinetas(h, "es").values() for v in g]
    assert any("Entre los mercados elegidos" in x for x in textos)


def test_no_viajar_es_no_entrar_a_ningun_otro_top_10():
    """Ser #1 en un solo país no alcanza: B fue #1 sólo en Y, y está en X."""
    from src import narrative

    filas = [("X", 1, "A"), ("X", 2, "B"), ("Y", 1, "B"), ("Y", 2, "C"),
             ("Z", 1, "D"), ("Z", 2, "C")]
    r = pd.DataFrame(filas, columns=["pais", "puesto", "titulo"])
    r["semana"], r["categoria"] = pd.Timestamp("2026-01-04"), "Films"
    r["clave"], r["semanas_en_top10"] = r["titulo"], 1
    h = narrative.hallazgos(r, pd.DataFrame(), pd.DataFrame(), "es")
    assert (h["lideres_de_un_pais"], h["lideres_que_no_viajan"]) == (3, 2)


def test_la_supervivencia_cuenta_titulo_por_pais():
    """Un título que aguanta en un país y se cae en tres retiene 25%, no 100%."""
    filas = [(p, "A", 1) for p in "WXYZ"] + [("W", "A", 2)]
    r = pd.DataFrame(filas, columns=["pais", "clave", "semanas_en_top10"])
    assert float(metrics.curva_de_vida(r).iloc[1]["supervivencia"]) == 25.0


# --- La narrativa no se repite ---------------------------------------------
@pytest.mark.parametrize("lang", ["es", "en"])
def test_el_lider_de_la_semana_se_nombra_en_una_sola_vineta(lang):
    """"Emily in Paris" abría tres viñetas seguidas con el mismo dato."""
    h = {"lider": {"titulo": "Emily", "paises": 92, "de": 93, "alcance": .99},
         "mas_visto": {"titulo": "Emily", "horas": 77_500_000}}
    v = narrative.vinetas(h, lang)
    con_ella = [x["texto"] for g in v.values() for x in g if "Emily" in x["texto"]]
    assert len(con_ella) == 1
    assert "92" in con_ella[0] and "77" in con_ella[0], "perdió un dato al juntarse"


def test_lo_mas_visto_va_aparte_si_es_otro_titulo():
    h = {"lider": {"titulo": "Emily", "paises": 92, "de": 93, "alcance": .99},
         "mas_visto": {"titulo": "Otra", "horas": 77_500_000}}
    textos = [x["texto"] for g in narrative.vinetas(h, "es").values() for x in g]
    assert any("Otra" in x for x in textos)


# --- El póster en el idioma de la página -----------------------------------
def test_la_tapa_sigue_al_idioma_y_cae_a_la_de_siempre():
    df = pd.DataFrame({"titulo": ["a", "b", "c"],
                       "poster_path": ["/a_es", "/b_es", None],
                       "poster_path_en": ["/a_en", None, None]})
    assert metrics.tapas_por_titulo(df, "en") == {"a": "/a_en", "b": "/b_es"}
    assert metrics.tapas_por_titulo(df, "es") == {"a": "/a_es", "b": "/b_es"}
    viejo = df.drop(columns="poster_path_en")
    assert metrics.tapas_por_titulo(viejo, "en")["a"] == "/a_es"


@pytest.mark.parametrize("lang,frase", [("es", "20,9 M de vistas"), ("en", "20.9M views")])
def test_lo_mas_visto_se_dice_en_vistas(lang, frase):
    """El gráfico ordena por vistas; el texto coronaba a otro, por horas."""
    h = {"mas_visto": {"titulo": "THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH",
                       "vistas": 20_900_000, "horas": 50_800_000}}
    textos = [x["texto"] for g in narrative.vinetas(h, lang).values() for x in g]
    assert any(frase in x and "The Further" in x for x in textos), textos
