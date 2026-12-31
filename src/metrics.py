"""Las métricas del tablero.

Todo acá se calcula sobre `ranking_paises.parquet`, que es una sola tabla. Esa
es la diferencia con el proyecto anterior: no hay que empatar fuentes con
relojes distintos para llegar a un número.

La métrica propia del proyecto es el **índice de gusto local**. La definición
está en `indice_gusto_local()` y es deliberadamente simple: cualquiera tiene
que poder reproducirla con el parquet y una planilla.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from src import config

# Un Top 10 tiene diez puestos. El peso baja linealmente: el #1 define el gusto
# de un país mucho más que el #10, pero el #10 no vale cero.
_PESOS_PUESTO = {p: (11 - p) / 55 for p in range(1, 11)}


def _miles(valor: float, decimales: int = 0, lang: str = "es") -> str:
    """Formato numérico con la convención del idioma activo."""
    if valor is None or pd.isna(valor):
        return "—"
    texto = f"{valor:,.{decimales}f}"
    if lang == "es":
        texto = texto.replace(",", "·").replace(".", ",").replace("·", ".")
    return texto


def fmt_entero(valor, lang: str = "es") -> str:
    return _miles(valor, 0, lang)


# "MM" y "mil" son abreviaturas castellanas: en modo inglés hay que decir "B"
# y "K". Tenerlas cableadas era el mismo tipo de fuga de idioma que ya se
# arrastró en el proyecto anterior, y encima en la cifra más grande del tablero.
_SUFIJOS = {
    "es": ((1e9, " MM"), (1e6, " M"), (1e3, " mil")),
    "en": ((1e9, "B"), (1e6, "M"), (1e3, "K")),
}


def fmt_compacto(valor, lang: str = "es") -> str:
    """1.234.567 -> "1,2 M". Para ejes y tarjetas, donde el dígito 7 no aporta."""
    if valor is None or pd.isna(valor):
        return "—"
    valor = float(valor)
    for corte, sufijo in _SUFIJOS.get(lang, _SUFIJOS["es"]):
        if abs(valor) >= corte:
            return _miles(valor / corte, 1, lang) + sufijo
    return _miles(valor, 0, lang)


def fmt_pct(valor, decimales: int = 1, lang: str = "es") -> str:
    if valor is None or pd.isna(valor):
        return "—"
    return _miles(float(valor), decimales, lang) + "%"


# --------------------------------------------------------------------------- #
# Alcance: cuántos países vieron lo mismo
# --------------------------------------------------------------------------- #
def sin_gritar(titulo: str) -> str:
    """Un título largo publicado todo en mayúsculas, en altas y bajas.

    "THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH" se llevaba la mitad del ancho
    del gráfico. Los cortos se dejan: "ONE PIECE" se llama así.
    """
    if titulo.isupper() and len(titulo) > 18:
        return re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)?",
                      lambda m: m.group().capitalize(), titulo)
    return titulo


def medida_de_volumen(semana: pd.DataFrame) -> str:
    """Con qué se ordena "lo más visto": vistas si las hay, si no horas.

    Netflix define las vistas como horas sobre duración, y ordena su propio
    Top 10 así desde junio de 2023. Por horas gana lo largo: la semana del
    27/12, una serie de 18 horas y 2,5 M de vistas quedaba arriba de una
    película con 19,9 M. Antes de esa fecha el dato no trae vistas.
    """
    if "vistas" in semana.columns and semana["vistas"].notna().any():
        return "vistas"
    return "horas_vistas"


def alcance_por_titulo(ranking: pd.DataFrame) -> pd.DataFrame:
    """Para cada (semana, categoría, título): en qué proporción de países entró.

    Es la pieza sobre la que se apoya todo lo demás. El denominador son los
    países **con datos esa semana**, no los 94: Netflix fue sumando países con
    el tiempo, y dividir por 94 en 2021 inventaría una caída que no existió.
    """
    if ranking.empty:
        return pd.DataFrame(
            columns=["semana", "categoria", "titulo", "paises", "alcance"]
        )

    disponibles = (
        ranking.groupby(["semana", "categoria"], observed=True)["pais"]
        .nunique()
        .rename("paises_con_datos")
    )
    conteo = (
        ranking.groupby(["semana", "categoria", "titulo"], observed=True)["pais"]
        .nunique()
        .rename("paises")
        .reset_index()
        .join(disponibles, on=["semana", "categoria"])
    )
    conteo["alcance"] = conteo["paises"] / conteo["paises_con_datos"]
    return conteo


def indice_gusto_local(
    ranking: pd.DataFrame, mundo: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Cuánto se despega el Top 10 de un país de lo que ve el resto del mundo.

    Definición, en una frase: **uno menos el alcance promedio ponderado de los
    títulos que ese país puso en su Top 10**.

      * Un país cuyo Top 10 son los diez títulos que están en todo el mundo
        da ≈ 0: ve exactamente lo global.
      * Un país cuyo Top 10 no aparece en ningún otro lado da ≈ 1.

    El peso por puesto evita que el décimo lugar pese lo mismo que el primero.
    No hay umbral de industria acá: el índice se compara contra sí mismo en el
    tiempo y contra los otros países, que es lo único honesto que se puede
    hacer con una métrica inventada para este tablero.

    `mundo` es el ranking de la misma ventana con **todos** los países. Hace
    falta siempre que `ranking` venga recortado por mercado: el filtro elige
    de quién se habla, no contra quién se compara. Sin él, con LATAM elegido
    el alcance se medía sobre siete países y Argentina daba 0,183 en vez de
    0,479 —otro número con el mismo nombre—.
    """
    if ranking.empty:
        return pd.DataFrame(columns=["semana", "pais", "categoria", "indice_local"])

    if mundo is not None and not mundo.empty:
        todos = indice_gusto_local(mundo)
        return todos[todos["pais"].isin(ranking["pais"].unique())].reset_index(
            drop=True
        )

    alc = alcance_por_titulo(ranking)
    datos = ranking.merge(alc, on=["semana", "categoria", "titulo"], how="left")
    datos["peso"] = datos["puesto"].map(_PESOS_PUESTO).astype(float)
    datos = datos.dropna(subset=["alcance", "peso"])
    datos["aporte"] = datos["alcance"] * datos["peso"]

    agregado = (
        datos.groupby(["semana", "pais", "categoria"], observed=True)
        .agg(aporte=("aporte", "sum"), peso=("peso", "sum"))
        .reset_index()
    )
    # Se divide por el peso efectivamente usado: si a un país le faltan puestos
    # esa semana, el índice no se castiga por los que no publicó.
    agregado["indice_local"] = 1 - (agregado["aporte"] / agregado["peso"])
    return agregado.drop(columns=["aporte", "peso"])


def ranking_paises_por_gusto(
    ranking: pd.DataFrame, mundo: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Un número por país: qué tan propio es su gusto en el período filtrado.

    Con `mundo`, el recorte de `ranking` decide qué países salen y el índice
    se sigue midiendo contra todos. Ver `indice_gusto_local`.
    """
    idx = indice_gusto_local(ranking, mundo)
    if idx.empty:
        return pd.DataFrame(columns=["pais", "indice_local", "semanas"])
    out = (
        idx.groupby("pais", observed=True)
        .agg(indice_local=("indice_local", "mean"), semanas=("semana", "nunique"))
        .reset_index()
    )
    # Un país con tres semanas de datos no entra en un ranking comparativo:
    # el promedio de tres puntos no mide un gusto, mide ruido.
    out = out[out["semanas"] >= config.SENAL_MIN_SEMANAS_PAIS]
    return out.sort_values("indice_local", ascending=False)


# --------------------------------------------------------------------------- #
# Títulos
# --------------------------------------------------------------------------- #
def titulos_globales(ranking: pd.DataFrame, semana=None) -> pd.DataFrame:
    """Los títulos que mandaron en todas partes, con su alcance."""
    alc = alcance_por_titulo(ranking)
    if alc.empty:
        return alc
    if semana is not None:
        alc = alc[alc["semana"] == semana]
    return alc.sort_values("alcance", ascending=False)


def permanencia(ranking: pd.DataFrame) -> pd.DataFrame:
    """Cuántas semanas aguantó cada título en el Top 10, y en cuántos países."""
    if ranking.empty:
        return pd.DataFrame(columns=["titulo", "categoria", "semanas", "paises"])
    return (
        ranking.groupby(["titulo", "categoria"], observed=True)
        .agg(
            semanas=("semana", "nunique"),
            paises=("pais", "nunique"),
            mejor_puesto=("puesto", "min"),
            apariciones=("puesto", "size"),
        )
        .reset_index()
        .sort_values(["semanas", "paises"], ascending=False)
    )


def cuota_local(ranking: pd.DataFrame, titulos: pd.DataFrame) -> pd.DataFrame:
    """Qué parte del Top 10 de cada país es contenido de su propio país.

    Es el equivalente de la "cuota de cine nacional" del proyecto anterior,
    pero ahora para 94 países en vez de uno. Depende del cruce con TMDB
    (`pais_origen`), así que se calcula sólo sobre los títulos cruzados y el
    tablero declara la cobertura al lado del número.
    """
    if ranking.empty or titulos.empty or "pais_origen" not in titulos.columns:
        return pd.DataFrame(columns=["pais", "cuota_local", "cubiertos"])

    mapa = titulos[["titulo", "categoria", "pais_origen"]].dropna(subset=["pais_origen"])
    datos = ranking.merge(mapa, on=["titulo", "categoria"], how="inner")
    if datos.empty:
        return pd.DataFrame(columns=["pais", "cuota_local", "cubiertos"])

    datos["es_local"] = datos["pais_iso2"].astype("string") == datos[
        "pais_origen"
    ].astype("string")
    return (
        datos.groupby("pais", observed=True)
        .agg(cuota_local=("es_local", "mean"), cubiertos=("es_local", "size"))
        .reset_index()
        .assign(cuota_local=lambda d: d["cuota_local"] * 100)
        .sort_values("cuota_local", ascending=False)
    )


def cobertura_enriquecimiento(ranking: pd.DataFrame, titulos: pd.DataFrame) -> float:
    """Qué porcentaje de las filas del ranking tiene género conocido.

    Se mide sobre filas y no sobre títulos a propósito: lo que importa es qué
    parte de lo que el tablero *muestra* está enriquecido, y un título que
    aparece en 90 países pesa noventa veces más que uno que apareció una vez.
    """
    if ranking.empty or titulos.empty or "tmdb_id" not in titulos.columns:
        return 0.0
    cruzados = titulos.loc[titulos["tmdb_id"].notna(), ["titulo", "categoria"]]
    if cruzados.empty:
        return 0.0
    marcadas = ranking.merge(cruzados, on=["titulo", "categoria"], how="inner")
    return 100.0 * len(marcadas) / len(ranking)


# --------------------------------------------------------------------------- #
# KPIs
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Kpi:
    """Una tarjeta del encabezado.

    `delta_texto` y `direccion` van juntos a propósito: la variación nunca se
    comunica sólo con color. Cada delta lleva flecha y texto, para que el signo
    se lea sin distinguir verde de rojo.
    """

    etiqueta: str
    valor: str
    delta_texto: str
    # "sube" | "baja" (mejor o peor) · "mas" | "menos" (sin juicio) · "neutro"
    direccion: str
    icono: str
    ayuda: str | None = None


def tapas_por_titulo(titulos: pd.DataFrame, lang: str = "es") -> dict[str, str]:
    """título → `poster_path`, en el idioma de la página cuando existe.

    TMDB tiene un póster por idioma y el ETL traía sólo el castellano, así que
    con la app en inglés —que es como se abre— las tapas decían otra cosa. Los
    paquetes anteriores a ese cambio no tienen la columna en inglés: ahí, y en
    el título al que le falte, se usa la de siempre.
    """
    if titulos is None or titulos.empty or "poster_path" not in titulos.columns:
        return {}
    tapa = titulos["poster_path"]
    if lang == "en" and "poster_path_en" in titulos.columns:
        tapa = titulos["poster_path_en"].where(titulos["poster_path_en"].notna(), tapa)
    hay = tapa.notna()
    return dict(zip(titulos.loc[hay, "titulo"].astype(str), tapa[hay].astype(str)))


def _sin_juicio(direccion: str) -> str:
    """La flecha sin el verde ni el rojo.

    Que un país vea cosas más propias no es bueno ni malo. Verde decía que sí.
    """
    return {"sube": "mas", "baja": "menos"}.get(direccion, direccion)


def _direccion(actual, previo, mejor_si_sube: bool = True) -> str:
    if previo is None or pd.isna(previo) or pd.isna(actual) or previo == 0:
        return "neutro"
    if actual == previo:
        return "neutro"
    sube = actual > previo
    return "sube" if sube == mejor_si_sube else "baja"


def _delta_texto(actual, previo, lang: str, sufijo: str = "") -> str:
    if previo is None or pd.isna(previo) or pd.isna(actual) or previo == 0:
        from src.i18n import t

        return t("sin_comparable", lang)
    from src.i18n import t

    var = 100 * (float(actual) - float(previo)) / abs(float(previo))
    # Un "+0,0%" promete un movimiento que no hubo: el signo invita a leer una
    # tendencia donde el valor se repitió. Mismo criterio que el "▲ 0" que los
    # medidores tampoco dibujan.
    if round(var, 1) == 0:
        return t("sin_cambios", lang)
    signo = "+" if var > 0 else "−"
    return f"{signo}{_miles(abs(var), 1, lang)}% {t('vs_previo', lang)}"


def kpis(
    ranking: pd.DataFrame,
    glob: pd.DataFrame,
    previo: pd.DataFrame | None = None,
    lang: str = "es",
    mundo: pd.DataFrame | None = None,
    mundo_previo: pd.DataFrame | None = None,
) -> list[Kpi]:
    """Las cinco tarjetas del encabezado, con variación contra la ventana previa.

    `mundo` y `mundo_previo` son las mismas dos ventanas sin filtro de país:
    el índice se mide contra ellas. Ver `indice_gusto_local`.
    """
    from src.i18n import t

    if ranking.empty:
        return []

    prev = previo if previo is not None and not previo.empty else None

    def _val(df, fn):
        return None if df is None else fn(df)

    paises = ranking["pais"].nunique()
    titulos = ranking["titulo"].nunique()
    semanas = ranking["semana"].nunique()
    horas = glob["horas_vistas"].sum(skipna=True) if not glob.empty else None
    idx = indice_gusto_local(ranking, mundo)
    gusto = float(idx["indice_local"].mean()) if not idx.empty else None

    prev_paises = _val(prev, lambda d: d["pais"].nunique())
    prev_titulos = _val(prev, lambda d: d["titulo"].nunique())
    prev_idx = _val(prev, lambda d: indice_gusto_local(d, mundo_previo))
    prev_gusto = (
        float(prev_idx["indice_local"].mean())
        if prev_idx is not None and not prev_idx.empty
        else None
    )

    return [
        Kpi(t("kpi_paises", lang), fmt_entero(paises, lang),
            _delta_texto(paises, prev_paises, lang), _direccion(paises, prev_paises),
            "earth-americas"),
        Kpi(t("kpi_semanas", lang), fmt_entero(semanas, lang),
            t("sin_comparable", lang), "neutro", "calendar-week"),
        Kpi(t("kpi_titulos", lang), fmt_entero(titulos, lang),
            _delta_texto(titulos, prev_titulos, lang),
            _direccion(titulos, prev_titulos), "film"),
        # Las horas son el único número de esta fila que NO responde al
        # filtro: Netflix las publica sólo para el Top 10 global. Puesta al
        # lado de cuatro KPIs que sí filtran, la cifra se lee como si fuera
        # de los mercados elegidos. El título lo dice y la ayuda lo explica.
        Kpi(t("kpi_horas", lang),
            fmt_compacto(horas, lang) if horas is not None else "—",
            t("sin_comparable", lang), "neutro", "clock",
            ayuda=t("aviso_horas_globales", lang)),
        Kpi(t("kpi_gusto", lang),
            _miles(gusto, 3, lang) if gusto is not None else "—",
            _delta_texto(gusto, prev_gusto, lang),
            _sin_juicio(_direccion(gusto, prev_gusto)), "fingerprint",
            ayuda=t("aviso_indice", lang)),
    ]


def lider_de_la_semana(ranking: pd.DataFrame, semana=None) -> dict | None:
    """El título más extendido de una semana, con un desempate declarado.

    Dos lugares del tablero afirman este mismo hecho. Con un empate, cada
    agregación lo resolvía a su manera —`idxmax()` se queda con el primero,
    `sort_values().index[-1]` con el último— y la pantalla nombraba dos
    títulos distintos para la misma cifra. El desempate se declara acá:

    1. más países,
    2. mejor puesto promedio (un título que lidera pesa más que uno décimo),
    3. orden alfabético, para que el resultado sea reproducible.
    """
    if ranking.empty:
        return None
    semana = ranking["semana"].max() if semana is None else semana
    foto = ranking[ranking["semana"] == semana]
    if foto.empty:
        return None

    por_titulo = (
        foto.groupby("titulo", observed=True)
        .agg(paises=("pais", "nunique"), puesto_medio=("puesto", "mean"))
        .reset_index()
        .sort_values(
            ["paises", "puesto_medio", "titulo"], ascending=[False, True, True]
        )
    )
    fila = por_titulo.iloc[0]
    total = int(foto["pais"].nunique())
    return {
        "titulo": str(fila["titulo"]),
        "paises": int(fila["paises"]),
        "de": total,
        "alcance": round(float(fila["paises"]) / total, 4) if total else None,
        "puesto_medio": round(float(fila["puesto_medio"]), 2),
        "semana": semana,
    }


# --------------------------------------------------------------------------- #
# Round 4 — "Mesa de catálogo"
#
# Las tres de abajo contestan preguntas de la industria, no del mundo. La
# diferencia es la unidad de análisis: el resto del archivo razona en países,
# y acá se razona en **títulos** y en **bloques de mercados**, que es como
# compra, programa y vende quien trabaja en esto.
# --------------------------------------------------------------------------- #

def afinidad_por_titulo(
    ranking: pd.DataFrame,
    pais: str,
    piso_global: int | None = None,
    piso_local: int | None = None,
) -> pd.DataFrame:
    """Qué títulos rinden en este mercado por encima de lo esperable.

    La pregunta de la VP de Contenido: *"¿qué funciona acá que no funciona
    afuera?"*. La cuenta es un **lift** contra un modelo nulo explícito: si el
    éxito de un título se repartiera parejo entre los países con datos, le
    tocarían `semanas_totales / n_países` semanas acá. La afinidad es cuántas
    veces eso se cumplió o se superó.

    Dos cosas que conviene no perder de vista al leerla:

    - **El modelo nulo es una convención, no una ley.** "Parejo entre países"
      ignora que los países no son del mismo tamaño. Es el único reparto que
      el dato sostiene, porque el Top 10 no trae volumen por país, y por eso
      se dice en la etiqueta del gráfico en vez de esconderlo.
    - **Sin piso, la métrica es ruido.** Un título con dos apariciones en un
      solo país da un múltiplo enorme y vacío. Con 20 semanas globales y 4
      locales ningún mercado baja de 32 títulos, así que el piso no vacía el
      gráfico de nadie.
    """
    if ranking.empty or not pais:
        return pd.DataFrame(
            columns=["clave", "titulo", "semanas_pais", "semanas_total", "afinidad"]
        )

    piso_global = config.AFINIDAD_PISO_GLOBAL if piso_global is None else piso_global
    piso_local = config.AFINIDAD_PISO_LOCAL if piso_local is None else piso_local

    n_paises = ranking["pais"].nunique()
    if not n_paises:
        return pd.DataFrame(
            columns=["clave", "titulo", "semanas_pais", "semanas_total", "afinidad"]
        )

    por_pais = (
        ranking[ranking["pais"] == pais]
        .groupby("clave", observed=True)
        .size()
        .rename("semanas_pais")
        .reset_index()
    )
    total = (
        ranking.groupby("clave", observed=True)
        .size()
        .rename("semanas_total")
        .reset_index()
    )
    nombres = ranking[["clave", "titulo"]].drop_duplicates("clave")

    d = por_pais.merge(total, on="clave").merge(nombres, on="clave")
    d = d[(d["semanas_total"] >= piso_global) & (d["semanas_pais"] >= piso_local)]
    if d.empty:
        return d.assign(afinidad=pd.Series(dtype="float64"))

    esperado = d["semanas_total"] / n_paises
    d["afinidad"] = (d["semanas_pais"] / esperado).round(3)
    return d.sort_values("afinidad", ascending=False).reset_index(drop=True)


def mercados_gemelos(ranking: pd.DataFrame, pais: str) -> pd.DataFrame:
    """Cuánto se parece el Top 10 de este mercado al de cada otro.

    La pregunta de Adquisiciones: *"¿qué territorios negocio juntos?"*. Se
    mide con Jaccard sobre el conjunto de títulos de la ventana — la parte
    compartida sobre la parte total— porque es simétrico y se lee como
    porcentaje sin explicación.

    Deliberadamente **no** pondera por puesto. Para decidir una licencia
    importa si el título estuvo o no estuvo en los dos mercados, no si en uno
    fue cuarto y en el otro sexto.
    """
    if ranking.empty or not pais:
        return pd.DataFrame(columns=["pais", "solapamiento", "compartidos"])

    por_pais = ranking.groupby("pais", observed=True)["clave"].apply(
        lambda s: set(s.dropna())
    )
    if pais not in por_pais.index:
        return pd.DataFrame(columns=["pais", "solapamiento", "compartidos"])

    propio = por_pais[pais]
    filas = []
    for otro, claves in por_pais.items():
        if otro == pais:
            continue
        union = propio | claves
        if not union:
            continue
        compartidos = propio & claves
        filas.append(
            {
                "pais": otro,
                "solapamiento": round(100.0 * len(compartidos) / len(union), 2),
                "compartidos": len(compartidos),
            }
        )
    if not filas:
        return pd.DataFrame(columns=["pais", "solapamiento", "compartidos"])
    return (
        pd.DataFrame(filas)
        .sort_values(["solapamiento", "pais"], ascending=[False, True])
        .reset_index(drop=True)
    )


def curva_de_vida(ranking: pd.DataFrame, semanas: int = 12) -> pd.DataFrame:
    """Cuántos títulos siguen vivos en la semana N desde que entraron.

    La corrección de Programación: *"mi eje X nunca es el calendario, es
    semana 1, semana 2, semana 3 desde el estreno"*. El eje deja de ser el
    almanaque y pasa a ser la edad del título dentro del Top 10.

    `semanas_en_top10` viene de la fuente, así que esto es un conteo y no una
    reconstrucción: no hay que adivinar cuándo debutó nada.

    **Se cuentan pares título × país, no títulos.** Con varios países a la
    vez, contar títulos únicos daba por vivo al que se había caído en 92 y
    aguantaba en uno: el mundo retenía "71%" a la semana 2 cuando el país
    medio retiene cerca de 60%, y Argentina, con 65%, parecía retener menos
    que el resto cuando retiene más. Con un solo país las dos cuentas son la
    misma.

    Ojo con el borde: un título que ya estaba en el Top 10 cuando arranca la
    ventana entra con su edad real, no con 1. Es lo correcto —su edad no se
    reinicia porque nosotros hayamos empezado a mirar— pero significa que la
    semana 1 no son "los estrenos de la ventana".
    """
    if ranking.empty or "semanas_en_top10" not in ranking.columns:
        return pd.DataFrame(columns=["semana_de_vida", "titulos", "supervivencia"])

    edad = pd.to_numeric(ranking["semanas_en_top10"], errors="coerce")
    base = ranking.assign(_edad=edad).dropna(subset=["_edad"])
    base = base[(base["_edad"] >= 1) & (base["_edad"] <= semanas)]
    if base.empty:
        return pd.DataFrame(columns=["semana_de_vida", "titulos", "supervivencia"])

    conteo = (
        base[["_edad", "pais", "clave"]].dropna().drop_duplicates()
        .groupby("_edad", observed=True)
        .size()
        .rename("titulos")
        .reset_index()
        .rename(columns={"_edad": "semana_de_vida"})
        .sort_values("semana_de_vida")
    )
    conteo["semana_de_vida"] = conteo["semana_de_vida"].astype(int)
    primera = float(conteo.iloc[0]["titulos"]) if len(conteo) else 0.0
    conteo["supervivencia"] = (
        (100.0 * conteo["titulos"] / primera).round(2) if primera else 0.0
    )
    return conteo.reset_index(drop=True)


def desglose_del_indice(
    ranking: pd.DataFrame, pais: str, semana=None, categoria: str = "Films"
) -> pd.DataFrame:
    """La cuenta del índice de gusto local, abierta título por título.

    No es una métrica nueva: es `indice_gusto_local()` sin agregar. Existe
    para poder **mostrar** cómo se calcula en vez de definirlo en prosa, que
    fue el pedido de Alberto el 2026-12-16: "no todo el mundo sabe lo que es
    el gusto global".

    Devuelve, para el Top 10 de un país en una semana: el puesto, el título,
    en qué proporción de países entró ese título (`alcance`) y cuánto pesa su
    puesto. El índice es `1 - sum(alcance * peso) / sum(peso)`, y con estas
    columnas cualquiera puede rehacer la cuenta a mano.
    """
    vacio = pd.DataFrame(
        columns=["puesto", "titulo", "alcance", "peso", "aporte"]
    )
    if ranking.empty:
        return vacio

    datos = ranking[ranking["pais"] == pais]
    if categoria is not None:
        datos = datos[datos["categoria"] == categoria]
    if datos.empty:
        return vacio

    if semana is None:
        semana = datos["semana"].max()
    datos = datos[datos["semana"] == semana]
    if datos.empty:
        return vacio

    # El alcance se calcula sobre el ranking COMPLETO, no sobre el del país:
    # la pregunta es en cuántos países del mundo entró cada título.
    alc = alcance_por_titulo(ranking)
    datos = datos.merge(alc, on=["semana", "categoria", "titulo"], how="left")
    datos["peso"] = datos["puesto"].map(_PESOS_PUESTO).astype(float)
    datos = datos.dropna(subset=["alcance", "peso"])
    datos["aporte"] = datos["alcance"] * datos["peso"]
    return (
        datos[["puesto", "titulo", "alcance", "peso", "aporte"]]
        .sort_values("puesto")
        .reset_index(drop=True)
    )


def ficha_mercado(
    ranking: pd.DataFrame, titulos: pd.DataFrame, pais: str
) -> dict:
    """Dónde cae un mercado concreto dentro del total.

    El Round 3 la pidió con una frase que no tiene vuelta: *"el ranking
    muestra doce arriba y doce abajo; si mi cliente está en el medio,
    desaparece"*. Un ranking de 93 países que sólo dibuja las puntas no
    contesta la única pregunta que trae quien trabaja en un país.

    Devuelve siempre el **puesto sobre el total**, esté donde esté, y lo
    mismo con la cuota local, que el mismo round señaló como *"el dato más
    fuerte del tablero"* escondido en el segundo gráfico de la segunda
    pestaña.

    El puesto del índice se cuenta de mayor a menor: 1 es el gusto más
    propio. El de la cuota, igual. Los empates comparten puesto (`min`), que
    es como se leen los rankings: dos primeros y ningún segundo, no dos
    países con puestos distintos y el mismo número.

    `{}` si el país no está en la ventana: antes de mostrar una ficha a
    medias, no mostrar ninguna.
    """
    if ranking.empty or not pais:
        return {}

    orden = ranking_paises_por_gusto(ranking)
    if orden.empty or pais not in set(orden["pais"]):
        return {}

    orden = orden.copy()
    orden["puesto"] = orden["indice_local"].rank(ascending=False, method="min")
    fila = orden[orden["pais"] == pais].iloc[0]

    ficha = {
        "pais": pais,
        "indice": round(float(fila["indice_local"]), 4),
        "puesto": int(fila["puesto"]),
        "de": int(len(orden)),
        "mediana": round(float(orden["indice_local"].median()), 4),
        "mas_propio": {
            "pais": str(orden.iloc[0]["pais"]),
            "indice": round(float(orden.iloc[0]["indice_local"]), 4),
        },
        "mas_global": {
            "pais": str(orden.iloc[-1]["pais"]),
            "indice": round(float(orden.iloc[-1]["indice_local"]), 4),
        },
    }

    # La cuota local, con su propio puesto. Puede faltar: depende de que el
    # cruce con TMDB sepa el país de origen del título.
    cuota = cuota_local(ranking, titulos)
    if not cuota.empty and pais in set(cuota["pais"]):
        cuota = cuota.copy()
        cuota["puesto"] = cuota["cuota_local"].rank(ascending=False, method="min")
        f = cuota[cuota["pais"] == pais].iloc[0]
        ficha["cuota"] = {
            "valor": round(float(f["cuota_local"]), 2),
            "puesto": int(f["puesto"]),
            "de": int(len(cuota)),
            "mediana": round(float(cuota["cuota_local"].median()), 2),
        }

    # Con quién se parece. Para un Country Manager es la pregunta siguiente:
    # si dos mercados ven lo mismo, se negocian juntos.
    gemelos = mercados_gemelos(ranking, pais)
    if not gemelos.empty:
        g = gemelos.iloc[0]
        ficha["gemelo"] = {
            "pais": str(g["pais"]),
            "solapamiento": round(float(g["solapamiento"]), 1),
        }

    return ficha


def dominio_semanal(ranking: pd.DataFrame) -> pd.DataFrame:
    """Por semana: el título más extendido en el puesto 1, y hasta dónde llegó.

    Devuelve `semana`, `categoria`, `titulo`, `paises`, `de` y `share`. El
    denominador es
    **el padrón de esa semana**, no el de hoy: el número de países con datos
    cambia a lo largo de la serie, y mezclarlos daría cosas como «número uno
    en 94 de 93 países».

    Netflix publica **dos** listas por país —películas y series—, cada una
    con su puesto 1. `share == 1` es un barrido completo **de una de ellas**:
    ningún país puso otro título primero en esa lista. En la otra podía haber
    veinte distintos, y los hubo.
    """
    vacia = pd.DataFrame(
        columns=["semana", "categoria", "titulo", "paises", "de", "share"]
    )
    if ranking.empty or "puesto" not in ranking.columns:
        return vacia

    primeros = ranking[ranking["puesto"] == 1]
    if primeros.empty:
        return vacia
    padron = (
        ranking.groupby(["semana", "categoria"], observed=True)["pais"]
        .nunique().rename("de").reset_index()
    )

    serie = (
        primeros.groupby(["semana", "categoria", "titulo"], observed=True)["pais"]
        .nunique().rename("paises").reset_index()
        .merge(padron, on=["semana", "categoria"], how="left")
        # Empate dentro de una semana: gana el que ordene primero por
        # nombre, para que la serie sea estable entre corridas.
        .sort_values(["paises", "titulo"], ascending=[False, True])
        .drop_duplicates("semana")
        .sort_values("semana")
        .reset_index(drop=True)
    )
    serie["titulo"] = serie["titulo"].astype(str)
    serie["de"] = serie["de"].astype(int)
    serie["share"] = serie["paises"] / serie["de"]
    return serie


# --------------------------------------------------------------------------- #
# Qué mira un mercado: géneros, orígenes, y películas contra series
# --------------------------------------------------------------------------- #
# TMDB clasifica películas y series con dos listas distintas: lo que del lado
# del cine es "Acción" y "Aventura", del lado de las series es "Action &
# Adventure". Sin juntarlas, un país que mira más series parecería tener otros
# gustos.
FAMILIA_DE_GENERO = {
    "Acción": "Acción y aventura", "Aventura": "Acción y aventura",
    "Action & Adventure": "Acción y aventura",
    "Ciencia ficción": "Ciencia ficción y fantasía",
    "Fantasía": "Ciencia ficción y fantasía",
    "Sci-Fi & Fantasy": "Ciencia ficción y fantasía",
    "Bélica": "Bélico y política", "Guerra": "Bélico y política",
    "War & Politics": "Bélico y política",
    "Familia": "Familiar e infantil", "Kids": "Familiar e infantil",
    "Suspenso": "Suspense",
}


def _apariciones(ranking: pd.DataFrame) -> pd.DataFrame:
    """Cuántos puestos de Top 10 ocupó cada título en cada país."""
    return (
        ranking.groupby(["pais", "titulo", "categoria"], observed=True)
        .size().rename("veces").reset_index()
        .astype({"pais": str, "titulo": str, "categoria": str})
    )


def _cuotas_contra_el_mundo(
    marcadas: pd.DataFrame, base: pd.Series, columna: str, pais: str,
) -> pd.DataFrame:
    """La cuota de cada `columna` en un país, y el promedio de los países.

    El promedio es de países y no de filas: un mercado, un voto. `base` es
    cuántos puestos con dato tiene cada país, que es el denominador.
    """
    tabla = (
        marcadas.groupby([columna, "pais"], observed=True)["veces"].sum()
        .unstack("pais").reindex(columns=base.index).fillna(0.0)
        .div(base, axis=1) * 100
    )
    salida = pd.DataFrame({"cuota": tabla[pais], "mundo": tabla.mean(axis=1)})
    salida["diferencia"] = salida["cuota"] - salida["mundo"]
    return salida.reset_index().sort_values(
        "cuota", ascending=False).reset_index(drop=True)


def generos_del_mercado(
    mundo: pd.DataFrame, titulos: pd.DataFrame, pais: str
) -> pd.DataFrame:
    """En qué parte de su Top 10 aparece cada género, contra el promedio.

    Se cuentan **todos** los géneros de un título y no sólo el primero de la
    lista: TMDB no los ordena por importancia. Por eso los porcentajes suman
    más de cien. El denominador son los puestos cuyo título tiene género.
    """
    vacio = pd.DataFrame(columns=["genero", "cuota", "mundo", "diferencia"])
    if mundo.empty or titulos.empty or "generos" not in titulos.columns:
        return vacio
    mapa = titulos.dropna(subset=["generos"])[["titulo", "categoria", "generos"]]
    mapa = mapa.astype(str).drop_duplicates(["titulo", "categoria"])
    datos = _apariciones(mundo).merge(mapa, on=["titulo", "categoria"])
    if pais not in set(datos["pais"]):
        return vacio
    base = datos.groupby("pais")["veces"].sum()
    sueltos = datos.assign(genero=datos["generos"].str.split(", ")).explode("genero")
    sueltos["genero"] = sueltos["genero"].replace(FAMILIA_DE_GENERO)
    # Una película de "Acción, Aventura" es una sola vez "Acción y aventura".
    sueltos = sueltos.drop_duplicates(["pais", "titulo", "categoria", "genero"])
    return _cuotas_contra_el_mundo(sueltos, base, "genero", pais)


def origen_de_lo_visto(
    mundo: pd.DataFrame, titulos: pd.DataFrame, pais: str
) -> pd.DataFrame:
    """De qué país viene lo que ocupa el Top 10 de un mercado.

    Mismo denominador que `cuota_local`: los puestos cuyo título tiene origen
    conocido. Así la barra del propio país da exactamente la cuota local.
    """
    vacio = pd.DataFrame(
        columns=["origen", "cuota", "mundo", "diferencia", "es_local"])
    if mundo.empty or titulos.empty or "pais_origen" not in titulos.columns:
        return vacio
    mapa = titulos.dropna(subset=["pais_origen"])[
        ["titulo", "categoria", "pais_origen"]]
    mapa = mapa.astype(str).drop_duplicates(["titulo", "categoria"])
    datos = _apariciones(mundo).merge(mapa, on=["titulo", "categoria"])
    if pais not in set(datos["pais"]):
        return vacio
    base = datos.groupby("pais")["veces"].sum()
    salida = _cuotas_contra_el_mundo(
        datos.rename(columns={"pais_origen": "origen"}), base, "origen", pais)
    propio = mundo.loc[mundo["pais"].astype(str) == pais, "pais_iso2"]
    salida["es_local"] = salida["origen"] == (
        str(propio.iloc[0]) if len(propio) else "")
    return salida


def indice_por_tipo(mundo: pd.DataFrame) -> pd.DataFrame:
    """El índice de cada país, por separado para películas y para series.

    El número único es el promedio de los dos, y puede esconder dos países
    distintos: Sri Lanka mira películas propias y las series de todo el mundo.
    """
    columnas = ["pais", "Films", "TV", "diferencia"]
    idx = indice_gusto_local(mundo)
    if idx.empty or idx["categoria"].nunique() < 2:
        return pd.DataFrame(columns=columnas)
    por = idx.groupby(["pais", "categoria"], observed=True).agg(
        indice=("indice_local", "mean"), semanas=("semana", "nunique"),
    ).reset_index()
    por = por[por["semanas"] >= config.SENAL_MIN_SEMANAS_PAIS]
    if por.empty:
        return pd.DataFrame(columns=columnas)
    por = por.astype({"pais": str, "categoria": str})
    tabla = por.pivot(index="pais", columns="categoria", values="indice").dropna()
    if not {"Films", "TV"} <= set(tabla.columns):
        return pd.DataFrame(columns=columnas)
    tabla["diferencia"] = tabla["Films"] - tabla["TV"]
    return (
        tabla.reset_index()[columnas]
        .sort_values("diferencia", key=abs, ascending=False)
        .reset_index(drop=True)
    )


# --------------------------------------------------------------------------- #
# El recorrido de un título
# --------------------------------------------------------------------------- #
def recorrido_de_titulo(
    ranking: pd.DataFrame, titulo: str, categoria: str, pais: str
) -> dict | None:
    """Por dónde pasó un título: semana a semana y país por país.

    `ranking` es la serie entera, sin filtros: quien busca un título quiere su
    historia, no el pedazo que cae en el período elegido.
    """
    if ranking.empty:
        return None
    r = ranking[(ranking["titulo"] == titulo) & (ranking["categoria"] == categoria)]
    if r.empty:
        return None
    r = r.assign(pais=r["pais"].astype(str))
    # Una serie puede ocupar dos puestos la misma semana, con dos temporadas:
    # es un país, y vale su mejor puesto.
    r = r.groupby(["semana", "pais"], observed=True)["puesto"].min().reset_index()
    semanal = r.groupby("semana").agg(
        paises=("pais", "nunique"), primeros=("puesto", lambda s: int((s == 1).sum())),
    ).reset_index()
    mio = r[r["pais"] == pais].set_index("semana")["puesto"]
    semanal["mi_puesto"] = semanal["semana"].map(mio)
    por_pais = r.groupby("pais").agg(
        semanas=("semana", "nunique"), mejor=("puesto", "min"),
    ).reset_index().sort_values(["semanas", "mejor"], ascending=[False, True])
    pico = semanal.loc[semanal["paises"].idxmax()]
    return {
        "semanal": semanal,
        "por_pais": por_pais.reset_index(drop=True),
        "paises": int(len(por_pais)),
        "semanas": int(len(semanal)),
        "desde": semanal["semana"].min(),
        "hasta": semanal["semana"].max(),
        "pico": int(pico["paises"]),
        "pico_semana": pico["semana"],
        "paises_numero_uno": int((por_pais["mejor"] == 1).sum()),
        "mis_semanas": int(len(mio)),
        "mi_mejor": int(mio.min()) if len(mio) else None,
    }
