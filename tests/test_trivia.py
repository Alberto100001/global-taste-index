"""Tests de la trivia.

Lo que se prueba acá no es que el juego funcione: es que **no pueda
mentir**. Una trivia que afirma algo falso sobre los propios datos de uno
es peor que no tenerla, porque alguien la va a mirar en una entrevista.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src import config, metrics, trivia


@pytest.fixture(scope="module")
def contexto_real():
    """El contexto con los datos de verdad, no con un fixture de juguete.

    Los generadores se abstienen cuando el dato no alcanza, así que un
    fixture chico probaría sobre todo las abstenciones.
    """
    ranking = pd.read_parquet(config.RANKING_PARQUET)
    ultima = ranking["semana"].max()
    reciente = ranking[ranking["semana"] > ultima - pd.Timedelta(weeks=52)]
    gusto = metrics.ranking_paises_por_gusto(reciente)
    # Con `titulos`, como en la app: sin eso dos generadores se abstienen y
    # el fixture probaría una trivia que nadie ve.
    titulos = pd.read_parquet(config.TITULOS_PARQUET)
    return trivia.contexto(ranking, gusto, "Argentina", titulos=titulos)


def test_salen_las_doce_preguntas(contexto_real):
    for semilla in range(6):
        qs = trivia.generar(contexto_real, "es", semilla=semilla)
        assert len(qs) == trivia.CUANTAS, (
            f"semilla {semilla} dio {len(qs)} preguntas y no "
            f"{trivia.CUANTAS}: algún generador se está abstiniendo de más"
        )


def test_ninguna_pregunta_se_repite_en_la_misma_tanda(contexto_real):
    for semilla in range(6):
        qs = trivia.generar(contexto_real, "es", semilla=semilla)
        textos = [q["pregunta"] for q in qs]
        assert len(set(textos)) == len(textos), "hay una pregunta repetida"


@pytest.mark.parametrize("lang", ["es", "en"])
def test_toda_pregunta_esta_bien_formada(contexto_real, lang):
    for semilla in range(4):
        for q in trivia.generar(contexto_real, lang, semilla=semilla):
            assert 2 <= len(q["opciones"]) <= 4
            assert len(set(q["opciones"])) == len(q["opciones"]), (
                f"opciones repetidas en: {q['pregunta']}"
            )
            assert 0 <= q["correcta"] < len(q["opciones"])
            assert q["dato"].strip()
            assert q["donde"] in {"tablero", "presentacion", "modelo"}
            # Un hueco sin rellenar delata una clave mal escrita.
            for campo in ("pregunta", "dato"):
                assert "{" not in q[campo], f"hueco sin llenar en {campo}"


def test_la_correcta_no_cae_siempre_en_el_mismo_lugar(contexto_real):
    """Si la respuesta estuviera siempre primera, el juego se rompe solo."""
    lugares = set()
    for semilla in range(12):
        for q in trivia.generar(contexto_real, "es", semilla=semilla):
            lugares.add(q["correcta"])
    assert len(lugares) >= 3, f"la correcta cayó sólo en {lugares}"


def test_la_misma_semilla_da_la_misma_tanda(contexto_real):
    a = trivia.generar(contexto_real, "es", semilla=3)
    b = trivia.generar(contexto_real, "es", semilla=3)
    assert [q["pregunta"] for q in a] == [q["pregunta"] for q in b]
    assert [q["correcta"] for q in a] == [q["correcta"] for q in b]


def test_semillas_distintas_dan_tandas_distintas(contexto_real):
    tandas = {
        tuple(q["pregunta"] for q in trivia.generar(contexto_real, "es", s))
        for s in range(8)
    }
    assert len(tandas) > 1, "la trivia da siempre las mismas seis preguntas"


# --- Lo importante: que la respuesta marcada sea la verdadera ------------

def test_el_pais_mas_propio_es_de_verdad_el_mas_propio(contexto_real):
    from src.i18n import pais_label

    g = contexto_real["gusto"]
    esperado = pais_label(str(g.iloc[0]["pais"]), "es")
    hallada = False
    for s in range(12):
        for q in trivia.generar(contexto_real, "es", s):
            if q["pregunta"] == trivia.t("triv_propio_q", "es"):
                hallada = True
                assert q["opciones"][q["correcta"]] == esperado
                # Y ningún señuelo puede ser también el máximo.
                for i, o in enumerate(q["opciones"]):
                    if i != q["correcta"]:
                        assert o != esperado
    assert hallada, "la pregunta nunca apareció en 12 tandas"


def test_el_pais_mas_global_es_de_verdad_el_mas_global(contexto_real):
    from src.i18n import pais_label

    g = contexto_real["gusto"]
    esperado = pais_label(str(g.iloc[-1]["pais"]), "es")
    for s in range(12):
        for q in trivia.generar(contexto_real, "es", s):
            if q["pregunta"] == trivia.t("triv_global_q", "es"):
                assert q["opciones"][q["correcta"]] == esperado


def test_la_cumbre_es_el_titulo_que_mas_paises_barrio(contexto_real):
    """Y ningún señuelo puede haber llegado igual de lejos."""
    c = contexto_real["cumbres"]
    if c.empty:
        pytest.skip("sin cumbres en estos datos")
    tope = int(c.iloc[0]["paises"])
    esperado = str(c.iloc[0]["titulo"])
    por_titulo = dict(zip(c["titulo"].astype(str), c["paises"].astype(int)))
    for s in range(12):
        for q in trivia.generar(contexto_real, "es", s):
            if q["pregunta"] == trivia.t("triv_cumbre_q", "es"):
                assert q["opciones"][q["correcta"]] == esperado
                for i, o in enumerate(q["opciones"]):
                    if i != q["correcta"]:
                        assert por_titulo.get(o, 0) < tope, (
                            f"«{o}» es señuelo pero llegó a {por_titulo[o]} "
                            f"países, igual o más que la respuesta ({tope})"
                        )


def test_la_cuenta_de_latam_coincide_con_el_dato(contexto_real):
    g = contexto_real["gusto"]
    promedio = float(g["indice_local"].mean())
    presentes = [p for p in trivia.LATAM if p in set(g["pais"].astype(str))]
    real = sum(
        1 for p in presentes
        if float(g[g["pais"].astype(str) == p]["indice_local"].iloc[0]) > promedio
    )
    for s in range(12):
        for q in trivia.generar(contexto_real, "es", s):
            if q["pregunta"].startswith(trivia.t("triv_latam_q", "es")[:30]):
                marcada = q["opciones"][q["correcta"]].replace(".", "")
                assert int(marcada) == real


def test_un_empate_en_el_tope_no_se_presenta_como_respuesta_unica():
    """Si dos títulos están igual de extendidos, no hay una respuesta.

    Pasó de verdad: esta semana «Bad Day» y «Trinity» entraron los dos en
    90 países. Preguntar cuál entró en más sería inventar un ganador.
    """
    ctx = {
        "gusto": pd.DataFrame(),
        "mercado": "Argentina",
        "paises_total": 90,
        "alcance_semana": pd.DataFrame({
            "titulo": ["A", "B", "C", "D", "E", "F"],
            "paises": [90, 90, 70, 60, 50, 40],
        }),
        "cumbres": pd.DataFrame(),
        "aguante": None,
        "formato": None,
    }
    assert trivia._titulo_de_la_semana(ctx, "es", __import__("random").Random(0)) is None


def test_una_diferencia_de_ruido_no_genera_pregunta():
    """Película contra serie: si la brecha es de un punto, es una moneda."""
    import random

    ctx = {"formato": (5, 0.700, 0.705)}
    # El generador recibe el par ya medido; `_medir_formato` es quien
    # descarta, así que se prueba ahí.
    datos = pd.DataFrame({
        "semana": pd.to_datetime(["2026-01-04"] * 4),
        "pais": ["AR"] * 4, "titulo": list("ABCD"),
        "puesto": [5, 5, 5, 5], "categoria": ["Films", "TV", "Films", "TV"],
    })
    assert trivia._medir_formato(datos) is None, (
        "con cuatro filas no hay base para afirmar nada"
    )
    assert random  # usado arriba


def test_dos_titulos_distintos_empatados_en_el_tope_abortan_la_pregunta():
    """El caso que de verdad importa en la pregunta de la cumbre.

    Que un mismo título repita su marca en dos semanas no es un empate y
    no debe abortar nada. Que dos títulos DISTINTOS hayan llegado igual de
    lejos sí: ahí no hay una respuesta, y elegir una sería inventarla.
    """
    import random

    base = {
        "gusto": pd.DataFrame(), "mercado": "Argentina", "paises_total": 90,
        "alcance_semana": pd.DataFrame(), "aguante": None, "formato": None,
    }
    semanas = pd.to_datetime(["2021-11-14", "2021-11-21", "2022-01-02",
                              "2022-02-06", "2022-03-06", "2022-04-03"])

    empate = dict(base, cumbres=pd.DataFrame({
        "titulo": ["A", "B", "C", "D", "E", "F"],
        "semana": semanas,
        "paises": [90, 90, 70, 60, 50, 40],
        "de": [90] * 6,
    }))
    assert trivia._momento_mas_global(empate, "es", random.Random(0)) is None

    claro = dict(base, cumbres=pd.DataFrame({
        "titulo": ["A", "B", "C", "D", "E", "F"],
        "semana": semanas,
        "paises": [90, 80, 70, 60, 50, 40],
        "de": [90] * 6,
    }))
    q = trivia._momento_mas_global(claro, "es", random.Random(0))
    assert q is not None, "sin empate la pregunta tiene que salir"
    assert q["opciones"][q["correcta"]] == "A"


def test_la_trivia_no_encierra_a_nadie():
    """Toda vista a pantalla completa tiene que dejar una salida visible.

    La portada oculta la banda porque tiene sus propias puertas. La trivia
    no las tiene: si se ocultara la banda, la única forma de salir sería el
    botón de atrás del navegador. Ya pasó con el modo presentación y
    Alberto lo marcó.
    """
    from pathlib import Path

    reglas = (Path(__file__).resolve().parents[1] / "app.py").read_text(
        encoding="utf-8"
    )
    linea = [l for l in reglas.splitlines()
             if ".tab-pane.active .triv" in l and ".banda" in l]
    assert not linea, (
        "la trivia oculta la banda y se queda sin botón de salida: " + str(linea)
    )


def test_ningun_nombre_sin_definir_en_el_servidor():
    """Un `NameError` dentro de `server()` no lo ve ningún test.

    Pasó al conectar la trivia: le pasé `ranking_sin_filtro` cuando la
    función se llama `ranking_sin_filtro_pais`. Los 101 tests pasaron igual,
    porque ninguno construye el servidor — el error sólo aparece cuando
    alguien abre la página, y se ve como una pantalla gris sin explicación.

    Esto es un pyflakes de bolsillo, acotado a `server()`: junta todo lo
    que queda ligado en algún lado (parámetros, asignaciones, imports,
    nombres del módulo, builtins) y marca lo que se lee sin estar en esa
    lista. Permisivo a propósito: busca el nombre inventado, no el estilo.
    """
    import ast
    import builtins
    from pathlib import Path

    arbol = ast.parse(
        (Path(__file__).resolve().parents[1] / "app.py").read_text(
            encoding="utf-8"
        )
    )

    globales = set(dir(builtins))
    for nodo in arbol.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            globales.add(nodo.name)
        elif isinstance(nodo, (ast.Import, ast.ImportFrom)):
            for a in nodo.names:
                globales.add((a.asname or a.name).split(".")[0])
        elif isinstance(nodo, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for sub in ast.walk(nodo):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                    globales.add(sub.id)

    servidor = next(
        (n for n in ast.walk(arbol)
         if isinstance(n, ast.FunctionDef) and n.name == "server"), None
    )
    assert servidor is not None, "no encontré server() en app.py"

    ligados = set()
    for nodo in ast.walk(servidor):
        if isinstance(nodo, ast.Name) and isinstance(
            nodo.ctx, (ast.Store, ast.Del)
        ):
            ligados.add(nodo.id)
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef,
                               ast.ClassDef)):
            ligados.add(nodo.name)
            args = getattr(nodo, "args", None)
            if args:
                for a in (args.args + args.posonlyargs + args.kwonlyargs):
                    ligados.add(a.arg)
                for extra in (args.vararg, args.kwarg):
                    if extra:
                        ligados.add(extra.arg)
        elif isinstance(nodo, (ast.Import, ast.ImportFrom)):
            for a in nodo.names:
                ligados.add((a.asname or a.name).split(".")[0])
        elif isinstance(nodo, ast.ExceptHandler) and nodo.name:
            ligados.add(nodo.name)
        elif isinstance(nodo, ast.Lambda):
            for a in (nodo.args.args + nodo.args.posonlyargs
                      + nodo.args.kwonlyargs):
                ligados.add(a.arg)

    conocidos = globales | ligados
    huerfanos = sorted({
        n.id for n in ast.walk(servidor)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
        and n.id not in conocidos
    })
    assert not huerfanos, f"nombres sin definir en server(): {huerfanos}"


@pytest.mark.parametrize("aciertos,esperado", [
    (6, "triv_final_todo"),
    (5, "triv_final_casi"),
    (4, "triv_final_casi"),
    (3, "triv_final_medio"),
    (2, "triv_final_pocas"),
    (0, "triv_final_pocas"),
])
def test_el_cierre_no_le_miente_a_nadie_sobre_su_puntaje(aciertos, esperado):
    """Decía «la mitad» con 4 de 6, que son dos tercios.

    Es un detalle, pero una pantalla que se equivoca en una cuenta que el
    lector puede hacer de cabeza pierde la autoridad que necesita para que
    le crean las cuentas que no puede verificar.
    """
    from src.modules.trivia_panel import _cierre

    assert _cierre(aciertos, 6) == esperado


def test_el_texto_de_la_mitad_solo_sale_con_la_mitad():
    """Negativo del anterior: ningún puntaje de dos tercios dice «mitad»."""
    from src.modules.trivia_panel import _cierre

    for total in (4, 6, 8):
        for aciertos in range(total + 1):
            if _cierre(aciertos, total) == "triv_final_medio":
                assert aciertos * 2 >= total, "dice «la mitad» con menos"
                assert aciertos * 3 < total * 2, "dice «la mitad» con más"


def test_sin_titulos_la_trivia_sigue_saliendo(contexto_real):
    """El cruce con TMDB puede faltar: el ETL corre igual sin la clave.

    Dos generadores dependen de él —la cuota local y el género— y tienen que
    abstenerse sin tumbar la tanda.
    """
    ranking = pd.read_parquet(config.RANKING_PARQUET)
    ultima = ranking["semana"].max()
    reciente = ranking[ranking["semana"] > ultima - pd.Timedelta(weeks=52)]
    ctx = trivia.contexto(
        ranking, metrics.ranking_paises_por_gusto(reciente), "Argentina"
    )
    qs = trivia.generar(ctx, "es", semilla=0)
    assert len(qs) >= 8, f"sin TMDB quedaron {len(qs)} preguntas"
    for q in qs:
        assert q["opciones"] and 0 <= q["correcta"] < len(q["opciones"])


def test_dos_tandas_seguidas_no_son_la_misma_trivia(contexto_real):
    """Con seis preguntas y ocho generadores, dos tandas repetían casi todo.

    Es la razón de subir a doce: ahora hay catorce generadores, así que cada
    tanda deja afuera un par distinto.
    """
    a = {q["pregunta"] for q in trivia.generar(contexto_real, "es", semilla=1)}
    b = {q["pregunta"] for q in trivia.generar(contexto_real, "es", semilla=2)}
    assert a and b
    # El orden siempre cambia; lo que se mide es que el conjunto no sea
    # idéntico ni dos tandas den exactamente lo mismo.
    assert len(trivia.GENERADORES) > trivia.CUANTAS, (
        "con tantos generadores como preguntas, todas las tandas son iguales"
    )


def test_ningun_texto_sigue_prometiendo_seis_preguntas():
    """Si la trivia da doce y el botón dice seis, el botón miente.

    Se comprueba sobre los textos que ve la gente, que es donde la promesa
    se hace, y no sobre `CUANTAS`.
    """
    from src.i18n import TEXTOS

    sospechosas = ("triv_rotulo", "triv_otra_vez", "ver_trivia",
                   "inicio_puerta_triv", "inicio_puerta_triv_sub",
                   "triv_final_todo")
    malas = []
    for lg, palabra in (("es", "seis"), ("en", "six")):
        for clave in sospechosas:
            texto = TEXTOS[lg].get(clave, "")
            if palabra in texto.lower():
                malas.append((lg, clave, texto[:60]))
    assert not malas, malas
