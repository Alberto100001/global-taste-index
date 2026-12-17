"""Las láminas con cada período que el tablero ofrece.

Alberto dijo que la presentación "no hace caso de los filtros". La obedece:
lo que pasaba es peor y se parece. Con el período en «Último mes» son cuatro
semanas, ningún país llega al mínimo de doce que pide el ranking de gusto, y
la lámina del índice salía diciendo:

    "— ve cosas que casi nadie ve: su índice es — sobre 1."

En cuerpo 30, proyectado. No es que ignore el filtro: es que lo obedece y
después no sabe decir que se quedó sin datos.
"""

from __future__ import annotations

import pathlib
import re

import pandas as pd
import pytest

from src import config, metrics, narrative, theme
from src.modules.presentacion import TOTAL_LAMINAS, _construir

# Las que ofrece el selector del tablero. El 0 es "todo el histórico".
VENTANAS = [4, 13, 26, 52, 0]


def _contexto(semanas_atras: int, lg: str = "es") -> dict:
    ranking = pd.read_parquet(config.RANKING_PARQUET)
    semanas = sorted(ranking["semana"].unique())
    if semanas_atras:
        semanas = semanas[-semanas_atras:]
    base = ranking[ranking["semana"].isin(semanas)]
    titulos = pd.read_parquet(config.TITULOS_PARQUET)
    glob = pd.read_parquet(config.GLOBAL_PARQUET)
    glob = glob[glob["semana"].isin(semanas)] if "semana" in glob.columns else glob
    foco = "Argentina"
    gusto = metrics.ranking_paises_por_gusto(base)
    pais_expl = str(gusto.iloc[0]["pais"]) if not gusto.empty else foco
    return dict(
        lg=lg, paleta=theme.CLARO,
        h=narrative.hallazgos(base, glob, titulos, lg),
        base=base, foco=foco, sem=semanas,
        af=metrics.afinidad_por_titulo(base, foco),
        gem=metrics.mercados_gemelos(base, foco),
        curva=metrics.curva_de_vida(base[base["pais"] == foco]),
        curva_global=metrics.curva_de_vida(base),
        desglose=metrics.desglose_del_indice(base, pais_expl),
        gusto=gusto, pais_expl=pais_expl, tapas={}, seleccion=[],
        barridos=metrics.dominio_semanal(ranking),
    )


def _textos(lam) -> list[str]:
    salida = [lam.titular or "", lam.rotulo or "", lam.pie or ""]
    salida += list(getattr(lam, "puntos", None) or [])
    return [x for x in salida if isinstance(x, str)]


pytestmark = pytest.mark.skipif(
    not pathlib.Path(config.RANKING_PARQUET).exists(), reason="todavía no hay parquet"
)


def test_ninguna_lamina_rellena_un_hueco_con_una_raya():
    """Se ataca la causa, no el síntoma.

    Un primer intento buscaba rayas en el texto armado y marcaba cualquiera
    rodeada de espacios. Daba falso positivo en `lam_expl_por_que`, donde la
    raya es puntuación legítima: *"está en {suyo} — la misma cuenta, con un
    resultado muy distinto"*. Una raya en el texto final no dice si es
    puntuación o un hueco vacío.

    Lo que sí se distingue es el patrón que la mete: `.get(clave, "—")`
    pone una raya donde iba un nombre o un número y sigue como si nada. Si
    el dato puede faltar, la lámina tiene que decirlo, no disimularlo.
    """
    fuente = (pathlib.Path(__file__).resolve().parents[1]
              / "src" / "modules" / "presentacion.py").read_text(encoding="utf-8")
    culpables = re.findall(r'\.get\([^)]*,\s*"—"\)', fuente)
    assert not culpables, f"rellenos con raya: {culpables}"


@pytest.mark.parametrize("ventana", VENTANAS)
def test_toda_lamina_dice_algo(ventana):
    """Aunque no haya datos, tiene que haber una frase."""
    ctx = _contexto(ventana)
    for i in range(TOTAL_LAMINAS):
        lam = _construir(i, **ctx)
        assert (lam.titular or "").strip() or (getattr(lam, "puntos", None)), (
            f"lámina {i} vacía con ventana {ventana}"
        )


def test_con_el_periodo_mas_corto_la_lamina_del_indice_explica_por_que():
    """No alcanza con callarse: hay que decir qué hacer.

    Cuatro semanas no llegan al mínimo de doce, así que no hay índice. La
    lámina tiene que nombrar el motivo y el arreglo, no quedar en blanco.
    """
    lam = _construir(3, **_contexto(4))
    texto = " ".join(_textos(lam)).lower()
    assert "corto" in texto or "short" in texto, texto[:150]
    assert str(config.SENAL_MIN_SEMANAS_PAIS) in " ".join(_textos(lam))


def test_el_cierre_no_propone_una_decision_sin_su_numero():
    """Es la lámina que queda proyectada al final.

    Antes decía "lo que funciona en — se compra para Argentina". Una
    decisión sin su dato no es una decisión.
    """
    for ventana in VENTANAS:
        lam = _construir(TOTAL_LAMINAS - 1, **_contexto(ventana))
        puntos = getattr(lam, "puntos", None) or []
        assert puntos, f"el cierre quedó sin puntos con ventana {ventana}"
        for p in puntos:
            assert "—" not in p, f"ventana {ventana}: {p}"


@pytest.mark.parametrize("ventana", [4, 52])
def test_las_laminas_cambian_cuando_cambia_el_periodo(ventana):
    """Lo que Alberto puso en duda. Se comprueba, no se afirma."""
    corto = [_construir(i, **_contexto(4)).titular for i in range(TOTAL_LAMINAS)]
    largo = [_construir(i, **_contexto(52)).titular for i in range(TOTAL_LAMINAS)]
    distintas = sum(1 for a, b in zip(corto, largo) if a != b)
    assert distintas >= 3, (
        f"sólo {distintas} láminas cambiaron entre 4 y 52 semanas"
    )


def test_lo_que_no_sigue_al_periodo_lo_dice():
    """La lámina 2 son los números de la ÚLTIMA SEMANA, no del período.

    Está bien que sea así —es la foto de la semana— pero antes no lo decía
    en ninguna parte, y al lado de láminas que sí cambian con el filtro se
    lee como si también cambiara. Alberto lo levantó como «la presentación
    no hace caso de los filtros»: los números eran los mismos con cuatro
    semanas y con doscientas ochenta y cinco.
    """
    from src.i18n import TEXTOS

    for lg, marca in (("es", "no cambian con el período"),
                      ("en", "do not move with the period")):
        assert marca in TEXTOS[lg]["lam_1_pie"], lg


def test_esos_dos_numeros_siguen_siendo_los_de_la_ultima_semana():
    """Si un día empiezan a moverse con el filtro, hay que sacar la aclaración."""
    import pandas as pd

    from src import narrative

    r = pd.read_parquet(config.RANKING_PARQUET)
    g = pd.read_parquet(config.GLOBAL_PARQUET)
    tt = pd.read_parquet(config.TITULOS_PARQUET)
    sem = sorted(r["semana"].unique())
    vistos = set()
    for v in (4, 52):
        s = sem[-v:]
        h = narrative.hallazgos(r[r["semana"].isin(s)], g[g["semana"].isin(s)], tt, "es")
        vistos.add((h.get("lideres_distintos"), h.get("lideres_de_un_pais")))
    assert len(vistos) == 1, (
        f"ahora sí cambian con el período {vistos}: sacá la aclaración del pie"
    )


@pytest.mark.parametrize("ventana", VENTANAS)
def test_ninguna_lamina_contrasta_algo_consigo_mismo(ventana):
    """«"The Body" hizo 1,4× ... "The Body", 1,4×», con las dos tapas iguales.

    Pasa con la ventana corta, cuando queda un solo título con datos. Un
    contraste necesita dos cosas distintas; si hay una sola, hay que decirlo.
    """
    ctx = _contexto(ventana)
    for i in range(TOTAL_LAMINAS):
        lam = _construir(i, **ctx)
        fichas = getattr(lam, "fichas", None) or []
        titulos = [getattr(f, "titulo", None) for f in fichas]
        titulos = [x for x in titulos if x]
        if len(titulos) == 2:
            assert titulos[0] != titulos[1], (
                f"lámina {i} con ventana {ventana} compara "
                f"«{titulos[0]}» consigo mismo"
            )


def test_ningun_texto_lleva_markdown_crudo():
    """El pie de una lámina es texto plano, no markdown.

    Se escribió `**esta semana**` para destacarlo y salió con los asteriscos
    impresos en pantalla, proyectado. Si algún día hace falta destacar algo
    ahí, hay que hacerlo con CSS.
    """
    from src.i18n import TEXTOS

    malas = [(lg, k) for lg in ("es", "en") for k, v in TEXTOS[lg].items()
             if isinstance(v, str) and ("**" in v or v.startswith("# "))]
    assert not malas, f"markdown crudo en textos que se muestran tal cual: {malas}"
