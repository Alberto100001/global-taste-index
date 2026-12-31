# -*- coding: utf-8 -*-
"""Las formas propias de la presentación.

Cinco láminas seguidas traían la misma barra horizontal celeste, y ninguna
emparejaba su forma con lo que decía su titular. Estos tests fijan lo que se
arregló, porque es la clase de cosa que un rediseño deshace sin querer.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from src import charts, config, geo, metrics, theme
from src.i18n import TEXTOS, t

PALETAS = [theme.CLARO, theme.OSCURO]


@pytest.fixture(scope="module")
def ranking():
    r = pd.read_parquet(config.RANKING_PARQUET)
    sem = sorted(r["semana"].unique())[-52:]
    return r[r["semana"].isin(sem)]


# --- El mapamundi -----------------------------------------------------------
def _pintados(fig):
    """país (ISO-3) -> valor, de todas las trazas del planisferio."""
    return {loc: z for tr in fig.data if tr.type == "choropleth"
            for loc, z in zip(tr.locations, tr.z)}


@pytest.mark.parametrize("tk", PALETAS)
def test_el_mapa_pinta_a_todos_los_paises(tk):
    """El titular dice "51 de 93": el mapa tiene que tener los 93."""
    total = list(geo.ISO3)[:93]
    con = total[:51]
    pintados = _pintados(charts.mapa_de_lideres(con, total, tk, "es"))
    assert len(pintados) == 93
    assert sum(pintados.values()) == 51


@pytest.mark.parametrize("tk", PALETAS)
def test_los_paises_que_no_se_ven_van_tambien_como_punto(tk):
    """Hong Kong o Martinica no tienen geometría a escala mundial: sin el
    punto, el mapa se los come sin decirlo."""
    total = ["Singapore", "Hong Kong", "Martinique", "Brazil"]
    fig = charts.mapa_de_lideres(["Singapore"], total, tk, "es")
    puntos = [tr for tr in fig.data if tr.type == "scattergeo" and tr.text]
    assert len(puntos) == 1 and len(puntos[0].text) == 3
    assert any("Singapur" in x for x in puntos[0].text)


def test_ningun_punto_se_pisa_con_otro():
    """A escala mundial, dos puntos a menos de 2,5 grados son uno solo."""
    from itertools import combinations
    for (a, pa), (b, pb) in combinations(geo.PUNTOS.items(), 2):
        assert math.dist(pa, pb) > 2.5, f"{a} y {b} se pisan"


def test_los_codigos_no_se_repiten_y_estan_los_dos():
    assert set(geo.ISO3) == set(geo.SIGLAS)
    assert len(set(geo.ISO3.values())) == len(geo.ISO3)
    assert len(set(geo.SIGLAS.values())) == len(geo.SIGLAS)
    assert set(geo.PUNTOS) <= set(geo.ISO3)


@pytest.mark.parametrize("tk", PALETAS)
def test_el_mapa_distingue_los_dos_grupos_sin_el_color(tk):
    """Dos grupos y una leyenda: identificarlos sólo por color no alcanza."""
    fig = charts.mapa_de_lideres(["Japan"], ["Japan", "Brazil"], tk, "es")
    assert fig.layout.showlegend, "el mapa tiene dos grupos y ninguna leyenda"
    en_leyenda = [tr for tr in fig.data if tr.showlegend]
    assert len(en_leyenda) == 2
    assert all(tr.name for tr in en_leyenda), "hay una entrada sin nombre"


def test_el_mapa_aguanta_que_no_haya_ninguno_marcado():
    fig = charts.mapa_de_lideres([], ["Japan", "Brazil", "Chile"],
                                 theme.OSCURO, "es")
    assert list(_pintados(fig).values()) == [0, 0, 0]


def test_todo_pais_de_los_datos_tiene_lugar_en_el_mapa(ranking):
    """El que importa.

    El mapa descarta en silencio al país que no esté en `geo.ISO3`. Si el ETL
    suma un mercado y nadie le pone código, la lámina dice "64 de 93" y pinta
    92, sin un solo error en el camino.
    """
    de_los_datos = {str(p) for p in ranking["pais"].unique()}
    sin_lugar = sorted(de_los_datos - set(geo.ISO3))
    assert not sin_lugar, f"sin código en src/geo.py: {sin_lugar}"


# --- Los grupos de países ---------------------------------------------------
def test_los_grupos_existen_en_los_datos(ranking):
    """LATAM eran siete países de los dieciocho que hay."""
    paises = {str(p) for p in ranking["pais"].unique()}
    assert len(config.LATAM) == 18
    assert set(config.LATAM) <= paises
    assert set(config.HISPANOHABLANTES) <= paises


# --- El enjambre de gusto --------------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_el_enjambre_muestra_todos_los_paises(tk, ranking):
    """La barra que reemplaza mostraba 24 de 93.

    Ése era el problema de fondo: el titular hablaba de los dos extremos y el
    gráfico escondía a dos tercios del mundo, incluido el mercado de quien
    mira si caía en el medio.
    """
    gusto = metrics.ranking_paises_por_gusto(ranking)
    fig = charts.enjambre_de_gusto(gusto, tk, "es",
                                   nombrados=[str(gusto.iloc[0]["pais"])])
    puntos = sum(len(tr.x) for tr in fig.data)
    assert puntos == len(gusto), f"dibujó {puntos} de {len(gusto)} países"


def test_el_enjambre_nombra_a_los_que_el_titular_nombra(ranking):
    gusto = metrics.ranking_paises_por_gusto(ranking)
    dos = [str(gusto.iloc[0]["pais"]), str(gusto.iloc[-1]["pais"])]
    fig = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es", nombrados=dos)
    escritos = [x for tr in fig.data for x in (tr.text or []) if x]
    assert len(escritos) == 2, f"escribió {escritos}"


def test_el_enjambre_no_cambia_de_forma_entre_recargas(ranking):
    """La dispersión vertical es determinista, no aleatoria.

    Un `random` haría que el gráfico se viera distinto en cada recarga sin
    que hubiera cambiado un solo dato, y en una presentación eso se nota.
    """
    gusto = metrics.ranking_paises_por_gusto(ranking)
    a = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    b = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    assert [list(t.y) for t in a.data] == [list(t.y) for t in b.data]


# --- El divergente ---------------------------------------------------------
def test_el_divergente_parte_en_lo_esperable():
    """1× cae en el cero del gráfico: a un lado de más, al otro de menos."""
    df = pd.DataFrame({"titulo": ["a", "b", "c"], "afinidad": [4.0, 1.0, 0.25]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    por_titulo = {t: x for tr in fig.data for t, x in zip(tr.y, tr.x)}
    assert por_titulo["b"] == pytest.approx(0.0), "1× no cayó en el cero"
    assert por_titulo["a"] > 0 and por_titulo["c"] < 0


def test_el_divergente_pesa_igual_los_dos_lados():
    """0,5× y 2× están igual de lejos de lo esperable, cada uno para su lado.

    En escala lineal no: 0,5× mide 0,5 y 2× mide 1, así que con un 20× en la
    misma lámina los que rinden de menos quedaban en un píxel y la mitad del
    titular no se veía.
    """
    df = pd.DataFrame({"titulo": ["mitad", "doble"], "afinidad": [0.5, 2.0]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    por_titulo = {t: x for tr in fig.data for t, x in zip(tr.y, tr.x)}
    assert abs(por_titulo["mitad"]) == pytest.approx(abs(por_titulo["doble"]))


def test_el_divergente_pinta_cada_lado_de_su_color():
    df = pd.DataFrame({"titulo": list("abcd"), "afinidad": [8.0, 2.0, 0.5, 0.1]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    colores = {tr.marker.color for tr in fig.data}
    assert colores == {theme.OSCURO["propio"], theme.OSCURO["comun"]}


# --- Un color, un significado ----------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_rendir_de_mas_es_del_mismo_color_en_el_tablero_y_en_la_lamina(tk):
    """Eran opuestos: azul de más en uno, ámbar de más en la otra."""
    df = pd.DataFrame({"clave": ["a", "b"], "titulo": ["a", "b"],
                       "afinidad": [4.0, 0.25], "semanas_pais": [3, 1],
                       "semanas_total": [9, 90]})
    tablero = charts.afinidad(df, tk, "es").data[0]
    de_tablero = dict(zip(tablero.y, tablero.marker.color))
    de_lamina = {t: tr.marker.color
                 for tr in charts.afinidad_divergente(df, tk, "es").data
                 for t in tr.y}
    assert de_tablero == de_lamina == {"a": tk["propio"], "b": tk["comun"]}


def test_el_mapa_de_la_portada_no_confunde_un_valor_con_la_falta_de_dato():
    """Tailandia y Filipinas parecían vacías: el medio de la escala era gris."""
    gusto = pd.DataFrame({"pais": ["Japan", "Thailand"],
                          "indice_local": [0.87, 0.6]})
    for tk in PALETAS:
        fig = charts.mapa_de_gusto(gusto, tk, "es",
                                   paises_total=["Japan", "Thailand", "Chile"])
        assert set(_pintados(fig)) == {"JPN", "THA", "CHL"}
        assert not {tk["ausencia"], tk["grid"]} & set(tk["rampa_propio"])


# --- El orden de las barras ------------------------------------------------
def test_dos_series_no_rompen_el_orden_de_las_barras():
    df = pd.DataFrame({"titulo": ["a", "b", "c", "c"],
                       "categoria": ["Films", "TV", "Films", "TV"],
                       "semanas": [27, 45, 30, 10], "paises": 1,
                       "mejor_puesto": 1})
    fig = charts.permanencia(df, theme.OSCURO, "es")
    largo = {n: x for tr in fig.data for n, x in zip(tr.y, tr.x)}
    orden = [largo[n] for n in fig.layout.yaxis.categoryarray]
    assert orden == sorted(orden) and len(orden) == 4


def test_mi_mercado_esta_en_el_ranking_aunque_caiga_en_el_medio():
    """Argentina es la 47 de 93 y el gráfico dibuja 12 y 12."""
    paises = sorted(geo.ISO3)[:60]
    df = pd.DataFrame({"pais": paises, "semanas": 52,
                       "indice_local": [1 - k / 60 for k in range(60)]})
    barras = charts.ranking_gusto(df, theme.OSCURO, "es",
                                  destacados={paises[29]}).data[0]
    assert len(barras.y) == 25
    marcadas = [n for n, c in zip(barras.y, barras.marker.color)
                if c == theme.OSCURO["foco"]]
    assert len(marcadas) == 1 and "30" in marcadas[0], marcadas


def test_el_divergente_no_explota_con_una_afinidad_de_cero():
    """Un título que no apareció nunca da 0, y log2(0) es menos infinito."""
    df = pd.DataFrame({"titulo": ["a", "b"], "afinidad": [0.0, 3.0]})
    fig = charts.afinidad_divergente(df, theme.OSCURO, "es")
    todos = [x for tr in fig.data for x in tr.x]
    assert all(math.isfinite(x) for x in todos), todos


# --- Los barridos ----------------------------------------------------------
def test_los_barridos_nombran_cada_titulo_una_sola_vez():
    """Cuatro barridos, dos títulos: escribir los cuatro nombres se pisaba."""
    assert charts._rotular_una_vez(["X", "X", "Y", "Y"]) == ["X", "", "Y", ""]


def test_el_techo_de_los_barridos_no_es_punteado():
    """El 100% de los barridos es el techo real, no una proyección.

    Punteado se leía como un umbral o una tendencia a futuro. (La diagonal
    del gráfico de calibración sí sigue punteada, y con razón: ahí la línea
    es el ideal contra el que se compara, no un dato.)
    """
    serie = pd.DataFrame({
        "semana": pd.to_datetime(["2021-07-04", "2021-11-14"]),
        "share": [0.8, 1.0], "titulo": ["A", "B"],
        "paises": [70, 94], "de": [90, 94],
    })
    fig = charts.barridos(serie, theme.OSCURO, "es")
    techos = [f for f in (fig.layout.shapes or [])
              if getattr(f.line, "dash", None) == "dash"]
    assert not techos, "el techo de los barridos volvió a ser punteado"


# --- Lo que vale para todas ------------------------------------------------
@pytest.mark.parametrize("tk", PALETAS)
def test_las_formas_nuevas_sobreviven_a_un_dataframe_vacio(tk):
    vacio = pd.DataFrame(columns=["titulo", "afinidad", "pais", "indice_local"])
    assert charts.afinidad_divergente(vacio, tk, "es") is not None
    assert charts.enjambre_de_gusto(vacio, tk, "es") is not None
    assert charts.mapa_de_lideres([], [], tk, "es") is not None


def test_el_enjambre_dice_donde_esta_la_mediana(ranking):
    """Sin la mediana el enjambre es una nube: se ve que se amontonan y no
    contra qué. Con la línea cada punto tiene un lado."""
    gusto = metrics.ranking_paises_por_gusto(ranking)
    fig = charts.enjambre_de_gusto(gusto, theme.OSCURO, "es")
    textos = [a.text for a in (fig.layout.annotations or [])]
    assert any("0," in x for x in textos), textos
    lineas = [f for f in (fig.layout.shapes or []) if f.type == "line"]
    assert lineas, "no hay línea de mediana"
    esperada = float(gusto["indice_local"].median())
    assert lineas[0].x0 == pytest.approx(esperada)


def test_el_enjambre_escribe_la_mediana_en_el_idioma_que_toca():
    """0,477 en español y 0.477 en inglés: la coma decimal es del idioma."""
    assert charts.metrics_miles(0.477, "es") == "0,477"
    assert charts.metrics_miles(0.477, "en") == "0.477"


# --- Que la lámina entre en la pantalla ------------------------------------
def test_la_lamina_se_encuadra_sola_al_pasar():
    """Medido en el navegador: el cromado ocupa 461 px de 1000.

    Sin encuadrar, cada lámina obligaba a scrollear a mano, y una
    presentación que se scrollea no se lee como una presentación. Con el
    encuadre, las nueve caen a 12 px del tope y entran enteras.
    """
    from src.modules import presentacion

    fuente = presentacion.JS_LAMINAS if hasattr(presentacion, "JS_LAMINAS") else ""
    if not fuente:
        ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
        fuente = ruta.read_text(encoding="utf-8")
    assert "function encuadrar" in fuente
    assert "lam-siguiente" in fuente and "lam-anterior" in fuente


def test_hay_aire_abajo_para_que_la_lamina_pueda_subir():
    """El encuadre no alcanza sin margen: el scroll llegaba a 325 de 398.

    Es la clase de línea de CSS que alguien borra por parecer decorativa.
    """
    app = (config.APP_DIR / "app.py").read_text(encoding="utf-8")
    assert ".lam-caja { margin-bottom:" in app, (
        "sin el margen de abajo la lámina más alta vuelve a quedar cortada"
    )


def test_el_boton_de_pantalla_completa_tiene_nombre():
    """Era un ícono solo, y por eso nadie sabía que la presentación ya podía
    ocupar la pantalla entera."""
    from src.i18n import TEXTOS

    assert TEXTOS["es"]["pantalla_completa"]
    assert TEXTOS["en"]["pantalla_completa"]
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert "texto_pantalla" in fuente


# --- El titular y el grafico tienen que decir lo mismo ---------------------
def test_los_extremos_salen_del_mismo_ranking_que_dibuja_el_enjambre(ranking):
    """Alberto lo encontró: «parece tener un bug, porque dice brazil».

    Con "LATAM" elegido, el titular salía de `hallazgos`, que calcula el
    índice sobre el ranking FILTRADO: 7 países, y el índice pasa a medir "no
    aparece en ningún otro país de LATAM" en vez de "del mundo". Decía que
    Brasil estaba en 0,234 mientras su punto, dibujado desde el ranking de
    los 93, caía en 0,473. La frase y el gráfico de la misma lámina
    afirmaban dos cosas distintas.
    """
    from src.modules.presentacion import _extremos_nombrables

    gusto = metrics.ranking_paises_por_gusto(ranking)
    latam = ["Argentina", "Brazil", "Mexico", "Chile", "Colombia", "Peru",
             "Uruguay"]
    for seleccion in ([], latam):
        alto, bajo, _ = _extremos_nombrables(gusto, seleccion, "es")
        for ficha in (alto, bajo):
            fila = gusto[gusto["pais"] == ficha["crudo"]]
            assert len(fila), f"{ficha['crudo']} no está en el enjambre"
            punto = float(fila.iloc[0]["indice_local"])
            assert punto == pytest.approx(ficha["indice"], abs=1e-3), (
                f"el titular dice {ficha['indice']} y el punto está en "
                f"{punto:.4f}"
            )


def test_con_un_filtro_se_nombran_paises_del_filtro(ranking):
    """Nombrar a Japón cuando se está mirando LATAM no le sirve a nadie."""
    from src.modules.presentacion import _extremos_nombrables

    gusto = metrics.ranking_paises_por_gusto(ranking)
    latam = ["Argentina", "Brazil", "Mexico", "Chile", "Colombia", "Peru",
             "Uruguay"]
    alto, bajo, del_filtro = _extremos_nombrables(gusto, latam, "es")
    assert del_filtro
    assert alto["crudo"] in latam and bajo["crudo"] in latam


def test_el_mercado_propio_no_se_nombra_dos_veces(ranking):
    """Si Argentina fuera además el extremo, la frase la diría dos veces:
    una como "tu mercado" y otra como "el que más mira lo suyo"."""
    from src.modules.presentacion import _extremos_nombrables

    gusto = metrics.ranking_paises_por_gusto(ranking)
    latam = ["Argentina", "Brazil", "Mexico", "Chile", "Colombia", "Peru",
             "Uruguay"]
    alto, bajo, _ = _extremos_nombrables(gusto, latam, "es",
                                         excluir="Argentina")
    assert "Argentina" not in (alto["crudo"], bajo["crudo"])


def test_la_lamina_del_indice_abre_con_el_mercado_elegido():
    """Con "Mi mercado: Argentina" en pantalla, el titular hablaba de
    Uruguay. Alberto: "me parece incoherente". Lo era."""
    for lg in ("es", "en"):
        titular = TEXTOS[lg]["lam_2_titular_mi"]
        assert titular.index("{mercado}") < titular.index("{alto}"), (
            "el extremo sigue apareciendo antes que el mercado propio"
        )
        assert "{puesto}" in titular and "{total}" in titular, (
            "el índice sin su puesto no se puede leer"
        )
        nota = TEXTOS[lg]["lam_2_contra_quien"]
        assert "{total}" in nota, (
            "la nota no dice contra cuántos mercados se compara"
        )


def test_la_lamina_del_indice_explica_arriba_por_que_ese_pais():
    """La explicación existía, pero en la cuarta oración de un párrafo que
    queda abajo del gráfico. Alberto preguntó igual, con la respuesta
    escrita en la pantalla."""
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert "nota: str" in fuente, "la lámina no tiene campo para la nota"
    i = fuente.index('nota=(')
    assert "lam_expl_por_que" in fuente[i:i + 200], (
        "la aclaración volvió al pie"
    )


# --- Lo que salio de los tres rounds de exposicion -------------------------
def test_la_portada_declara_de_que_esta_hecho_el_dato():
    """Las tres preguntas del primer round fueron la misma: ¿93 es Netflix
    entero? ¿el Top 10 es un volumen? Ninguna estaba contestada."""
    for lang in ("es", "en"):
        texto = t("lam_0_alcance", lang, total="93")
        bajo = texto.lower()
        assert "190" in texto, "no dice que Netflix opera en más mercados"
        assert ("orden" in bajo or "ranking" in bajo), (
            "no aclara que el Top 10 es un orden y no un volumen"
        )


def test_el_parecido_entre_mercados_trae_su_referencia():
    """«84% de parecido. ¿Y es mucho?» Sin la mediana no se puede saber."""
    for lang in ("es", "en"):
        texto = t("lam_4_referencia", lang, pais="Argentina", cuantos="92",
                  mediana="34%", alto="82%")
        assert "34%" in texto and "92" in texto


def test_el_titular_del_indice_no_promete_tres_decimales(ranking):
    """Un promedio sobre 52 semanas por 10 puestos no sostiene la tercera
    cifra. Sirve para ordenar, no para leerla."""
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert 'i_alto=metrics._miles(alto.get("indice"), 2, lg)' in fuente, (
        "el titular del índice volvió a tres decimales"
    )


def test_la_curva_de_vida_no_mezcla_unidades():
    """Decía «De cada 100 títulos… {s2} siguen» y en {s2} imprimía un
    porcentaje: «de cada 100, 65% siguen». Dos unidades en una frase."""
    for lang in ("es", "en"):
        plantilla = TEXTOS[lang]["lam_5_titular"]
        assert "100" not in plantilla, (
            "vuelve a decir «de cada 100» mientras el hueco trae un %"
        )


def test_la_presentacion_se_encuadra_tambien_al_entrar():
    """Se llega a la primera lámina desde la portada del sitio, sin tocar
    ningún botón de la barra, así que el encuadre por clic no corría: caía
    a 461 px del borde con su parte de abajo afuera."""
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert "encuadrarInsistiendo" in fuente and "visibleAntes" in fuente, (
        "no hay encuadre al entrar a la presentación"
    )
    assert "function encuadrar" in fuente


def test_el_encuadre_comprueba_que_llego():
    """El scroll suave se anima con requestAnimationFrame: no corre con la
    pestaña en segundo plano, y un cambio de alto a mitad lo cancela.
    Medido en producción: con 'instant' caía a 12 px, con 'smooth' el
    scroll se quedaba en cero."""
    ruta = config.APP_DIR / "src" / "modules" / "presentacion.py"
    fuente = ruta.read_text(encoding="utf-8")
    assert "'instant'" in fuente, "no hay salto de respaldo si no llegó"
    i = fuente.index("function encuadrar")
    assert "'instant'" in fuente[i:i + 1800], (
        "el respaldo no está dentro de encuadrar()"
    )


# ---------------------------------------------------------------------- #
# Textos sueltos
# ---------------------------------------------------------------------- #
def test_ningun_texto_se_pide_con_una_clave_que_no_existe():
    """El pie de cada lámina decía "⟨fuente⟩" y ningún test lo veía."""
    import re
    from pathlib import Path

    from src.i18n import TEXTOS

    raiz = Path(__file__).resolve().parents[1]
    faltan = {
        (archivo.name, clave, idioma)
        for archivo in [raiz / "app.py", *(raiz / "src").rglob("*.py")]
        for clave in re.findall(r"""\bt\(\s*["']([a-z0-9_]+)["']""",
                                archivo.read_text(encoding="utf-8"))
        for idioma in ("es", "en") if clave not in TEXTOS[idioma]
    }
    assert not faltan


def test_la_portada_anuncia_las_laminas_que_hay():
    from src.i18n import t
    from src.modules.presentacion import TOTAL_LAMINAS

    palabra = {8: ("Ocho", "Eight"), 9: ("Nueve", "Nine"), 10: ("Diez", "Ten")}
    es, en = palabra[TOTAL_LAMINAS]
    assert t("inicio_puerta_pres_sub", "es").startswith(es + " ")
    assert t("inicio_puerta_pres_sub", "en").startswith(en + " ")


def test_sin_filtro_nadie_eligio_mercados():
    """Decía "De los mercados que elegiste" sin que hubiera uno elegido."""
    import pandas as pd

    from src.modules.presentacion import _extremos_nombrables

    gusto = pd.DataFrame({"pais": ["Japan", "Argentina", "Uruguay", "Serbia"],
                          "indice_local": [.8, .5, .45, .4]})
    alto, bajo, del_filtro = _extremos_nombrables(gusto, [], "es", "Argentina")
    assert (alto["crudo"], bajo["crudo"], del_filtro) == ("Japan", "Serbia", False)
    alto, bajo, del_filtro = _extremos_nombrables(
        gusto, ["Argentina", "Uruguay", "Serbia"], "es", "Argentina")
    assert (alto["crudo"], bajo["crudo"], del_filtro) == ("Uruguay", "Serbia", True)
    # Un solo elegido además del propio no alcanza para dar una escala.
    alto, bajo, del_filtro = _extremos_nombrables(
        gusto, ["Argentina", "Uruguay"], "es", "Argentina")
    assert (alto["crudo"], bajo["crudo"], del_filtro) == ("Japan", "Serbia", False)


# ---------------------------------------------------------------------- #
# Lo que se agregó el 2026-12-31
# ---------------------------------------------------------------------- #
def test_un_grupo_grande_no_llena_el_ranking_de_renglones():
    """Con los 18 de LATAM resaltados eran 42 barras en el mismo alto."""
    paises = sorted(geo.ISO3)
    df = pd.DataFrame({"pais": paises, "semanas": 52,
                       "indice_local": [1 - k / 100 for k in range(len(paises))]})
    barras = charts.ranking_gusto(df, theme.OSCURO, "es",
                                  destacados=set(config.LATAM)).data[0]
    assert len(barras.y) <= 28
    marcadas = [c for c in barras.marker.color if c == theme.OSCURO["foco"]]
    assert len(marcadas) == 18, "un país elegido no puede faltar"


def test_el_top_10_ordena_por_vistas_y_cae_a_horas():
    """Por horas, una serie larga le ganaba a una película ocho veces más vista."""
    df = pd.DataFrame({"titulo": ["larga", "corta"], "tipo": ["TV", "Films"],
                       "horas_vistas": [47e6, 33e6], "vistas": [2.5e6, 19.9e6]})
    fig = charts.top_global(df, theme.OSCURO, "es")
    assert fig.layout.yaxis.categoryarray[-1] == "corta"
    fig = charts.top_global(df.assign(vistas=float("nan")), theme.OSCURO, "es")
    assert fig.layout.yaxis.categoryarray[-1] == "larga"


@pytest.fixture(scope="module")
def titulos():
    return pd.read_parquet(config.TITULOS_PARQUET)


def test_la_barra_del_propio_pais_es_la_cuota_local(ranking, titulos):
    """Dos gráficos de la misma pestaña no pueden dar dos números distintos."""
    cuota = metrics.cuota_local(ranking, titulos).set_index("pais")["cuota_local"]
    for pais in ("Argentina", "Japan", "France"):
        o = metrics.origen_de_lo_visto(ranking, titulos, pais)
        assert o["cuota"].sum() == pytest.approx(100)
        assert o[o["es_local"]]["cuota"].iloc[0] == pytest.approx(cuota[pais])


def test_el_genero_no_cuenta_dos_veces_la_misma_familia():
    """"Acción, Aventura" es una vez "Acción y aventura", no dos."""
    mundo = pd.DataFrame({"pais": ["A", "A", "B"], "titulo": ["x", "y", "x"],
                          "categoria": "Films", "pais_iso2": "AA"})
    tit = pd.DataFrame({"titulo": ["x", "y"], "categoria": "Films",
                        "generos": ["Acción, Aventura", "Drama"]})
    g = metrics.generos_del_mercado(mundo, tit, "A").set_index("genero")
    assert g.loc["Acción y aventura", "cuota"] == 50
    assert g.loc["Acción y aventura", "mundo"] == 75   # 50 en A, 100 en B


def test_el_indice_por_tipo_promedia_el_indice_de_siempre(ranking):
    por = metrics.indice_por_tipo(ranking).set_index("pais")
    junto = metrics.ranking_paises_por_gusto(ranking).set_index("pais")["indice_local"]
    for pais in ("Argentina", "Sri Lanka", "Japan"):
        assert por.loc[pais, ["Films", "TV"]].mean() == pytest.approx(junto[pais], abs=.005)
    una = ranking[ranking["categoria"] == "Films"]
    assert metrics.indice_por_tipo(una).empty


def test_el_recorrido_cuenta_paises_y_no_temporadas():
    """Una serie con dos temporadas en la lista es un país, no dos."""
    s1, s2 = pd.Timestamp("2026-01-04"), pd.Timestamp("2026-01-11")
    r = pd.DataFrame({
        "semana": [s1, s1, s1, s2], "pais": ["A", "A", "B", "B"],
        "titulo": "x", "categoria": "TV", "puesto": [3, 1, 5, 2]})
    rec = metrics.recorrido_de_titulo(r, "x", "TV", "A")
    assert (rec["paises"], rec["semanas"], rec["pico"]) == (2, 2, 2)
    assert (rec["mi_mejor"], rec["mis_semanas"], rec["paises_numero_uno"]) == (1, 1, 1)
    assert metrics.recorrido_de_titulo(r, "x", "Films", "A") is None
    nunca = metrics.recorrido_de_titulo(r, "x", "TV", "Z")
    assert nunca["mi_mejor"] is None
    for pais, dato in (("A", rec), ("Z", nunca)):
        assert charts.recorrido_semanal(dato, "TV", pais, theme.OSCURO) is not None


@pytest.mark.parametrize("lang", ["es", "en"])
def test_todo_origen_de_los_datos_tiene_nombre(titulos, lang):
    from src.i18n import origen_label
    sin = {o for o in titulos["pais_origen"].dropna().astype(str).unique()
           if origen_label(o, lang) == o}
    # Uno o dos títulos de un país nuevo no rompen nada: se ve su código.
    assert len(sin) <= 3, sin


def test_la_presentacion_descargada_trae_el_mapa_adentro(monkeypatch):
    """Promete abrirse en un avión: el mapa no puede depender de internet."""
    import io
    from src.modules import presentacion as p

    p._bajar_geometria.cache_clear()
    monkeypatch.setattr(p.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(
        b'{"objects": {"countries": "</script>"}}'))
    html = p._geometria_embebida()
    assert "topojson:{world_110m:{" in html and html.count("</script>") == 1

    # El nombre tiene que ser el que Plotly arma: alcance + resolución.
    g = charts.mapa_de_lideres(["Japan"], ["Japan", "Chile"],
                               theme.OSCURO, "es").layout.geo
    assert f"{g.scope or 'world'}_{g.resolution or 110}m" == "world_110m"

    def sin_red(*a, **k):
        raise OSError("sin red")
    p._bajar_geometria.cache_clear()
    monkeypatch.setattr(p.urllib.request, "urlopen", sin_red)
    assert p._geometria_embebida() == ""
    p._bajar_geometria.cache_clear()


def test_un_nombre_largo_se_parte_y_uno_corto_no():
    assert charts._en_dos_renglones("Japón") == "Japón"
    assert charts._en_dos_renglones("Emiratos Árabes Unidos") == "Emiratos<br>Árabes Unidos"
    assert charts._en_dos_renglones("<b>Nueva Caledonia</b>") == "<b>Nueva<br>Caledonia</b>"


def test_ninguna_pestania_del_tablero_junta_mas_de_cinco_graficos():
    """Cada gráfico le cuesta casi un segundo al navegador: con ocho juntos, la
    pestaña tardaba doce."""
    import re
    fuente = (config.APP_DIR / "app.py").read_text(encoding="utf-8")
    actos = fuente[fuente.index("def actos():"):fuente.index('id="acto",')]
    for panel in actos.split("ui.nav_panel(")[1:]:
        cuantos = len(re.findall(r"output_widget\(", panel))
        assert cuantos <= 5, panel[:60]


def test_cambiar_de_idioma_no_reenvia_lo_elegido():
    """El mensaje llegaba cinco segundos tarde y pisaba el filtro recién puesto."""
    fuente = (config.APP_DIR / "app.py").read_text(encoding="utf-8")
    cuerpo = fuente[fuente.index("async def _retraducir_filtros"):]
    cuerpo = cuerpo[:cuerpo.index("# Qué vista está arriba")]
    codigo = cuerpo.split('"""')[2]
    assert "ui.update_select" not in codigo and "input." not in codigo
