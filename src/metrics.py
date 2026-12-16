"""Las métricas del tablero.

Todo acá se calcula sobre `ranking_paises.parquet`, que es una sola tabla. Esa
es la diferencia con el proyecto anterior: no hay que empatar fuentes con
relojes distintos para llegar a un número.

La métrica propia del proyecto es el **índice de gusto local**. La definición
está en `indice_gusto_local()` y es deliberadamente simple: cualquiera tiene
que poder reproducirla con el parquet y una planilla.
"""
from __future__ import annotations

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


def indice_gusto_local(ranking: pd.DataFrame) -> pd.DataFrame:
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
    """
    if ranking.empty:
        return pd.DataFrame(columns=["semana", "pais", "categoria", "indice_local"])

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


def ranking_paises_por_gusto(ranking: pd.DataFrame) -> pd.DataFrame:
    """Un número por país: qué tan propio es su gusto en el período filtrado."""
    idx = indice_gusto_local(ranking)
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
    direccion: str  # "sube" | "baja" | "neutro"
    icono: str
    ayuda: str | None = None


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
) -> list[Kpi]:
    """Las cinco tarjetas del encabezado, con variación contra la ventana previa."""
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
    idx = indice_gusto_local(ranking)
    gusto = float(idx["indice_local"].mean()) if not idx.empty else None

    prev_paises = _val(prev, lambda d: d["pais"].nunique())
    prev_titulos = _val(prev, lambda d: d["titulo"].nunique())
    prev_idx = _val(prev, lambda d: indice_gusto_local(d))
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
        Kpi(t("kpi_horas", lang),
            fmt_compacto(horas, lang) if horas is not None else "—",
            t("sin_comparable", lang), "neutro", "clock"),
        Kpi(t("kpi_gusto", lang),
            _miles(gusto, 3, lang) if gusto is not None else "—",
            _delta_texto(gusto, prev_gusto, lang),
            _direccion(gusto, prev_gusto), "fingerprint",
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
