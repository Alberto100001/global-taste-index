"""El predictor de permanencia, con sus diagnósticos.

**Qué predice.** Dado un título que hoy está en el Top 10 de un país, la
probabilidad de que la semana que viene siga estando. Es clasificación
binaria, y conviene decirlo fuerte porque cambia qué métricas aplican: **R²
no está definido acá**. Sus equivalentes son el pseudo-R² de McFadden y el
Brier score, y los dos están más abajo.

**Por qué a mano y no con sklearn.** Dos razones, en este orden:

1. `scikit-learn` arrastra `scipy`: cerca de 100 MB sumados al bundle. Este
   proyecto ya se murió una vez en shinyapps.io por memoria, con 70 MB de
   datos en RAM. No vale la pena el riesgo para un modelo de seis variables.
2. `sklearn.LogisticRegression` **no devuelve errores estándar**, así que no
   da p-valores. Lo normal sería `statsmodels`, que sí; pero si hay que
   sumar una dependencia igual, sesenta líneas de IRLS se explican enteras
   en una entrevista y una llamada a una librería no.

El ajuste es Newton-Raphson / IRLS, que para una logística converge en
menos de diez iteraciones. La inversa del Hessiano en el óptimo es la
matriz de covarianzas de los coeficientes: de ahí salen los errores
estándar, el estadístico de Wald y los p-valores.

**El ajuste corre offline.** `python -m src.modelo` entrena y deja los
coeficientes y los diagnósticos en `data/processed/modelo.json`. La app sólo
lee ese archivo y multiplica. Entrenar sobre medio millón de filas al
levantar la app reventaría el plan gratuito, y además el modelo no cambia
entre visitas: cambia cuando corre el ETL.

**La validación es fuera de tiempo, no aleatoria.** Partir al azar una serie
temporal deja semanas del futuro en el entrenamiento y mide de más. Acá se
entrena con todo menos las últimas semanas y se mide sobre ésas, que es lo
que de verdad va a pasar cuando el modelo prediga el lunes que viene.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

log = logging.getLogger(__name__)

# Las variables, en el orden en que entran a la matriz.
VARIABLES = [
    "puesto",
    "delta_puesto",
    "semanas_en_top10",
    "paises",
    "es_serie",
    "es_nuevo",
]

SEMANAS_DE_PRUEBA = 52


def preparar(ranking: pd.DataFrame) -> pd.DataFrame:
    """Arma la tabla de casos: una fila por título, país y semana.

    Todas las variables se miden con lo que se sabe **en** la semana t. Meter
    acá cualquier cosa de t+1 sería fuga de información: el modelo mediría
    espectacular y no serviría para nada.
    """
    if ranking.empty:
        return pd.DataFrame(columns=VARIABLES + ["objetivo", "semana"])

    df = ranking[
        ["semana", "pais", "titulo", "categoria", "puesto", "semanas_en_top10"]
    ].copy()
    df["pais"] = df["pais"].astype(str)
    df["titulo"] = df["titulo"].astype(str)

    semanas = sorted(df["semana"].unique())
    pos = {s: i for i, s in enumerate(semanas)}
    df["i"] = df["semana"].map(pos)

    # Cuántos países tienen el título esa semana: el alcance global de hoy.
    alcance = (
        df.groupby(["i", "titulo"], observed=True)["pais"]
        .nunique().rename("paises").reset_index()
    )
    df = df.merge(alcance, on=["i", "titulo"], how="left")

    # El puesto de la semana pasada, para el movimiento.
    previo = df[["i", "pais", "titulo", "puesto"]].copy()
    previo["i"] = previo["i"] + 1
    previo = previo.rename(columns={"puesto": "puesto_previo"})
    df = df.merge(previo, on=["i", "pais", "titulo"], how="left")

    df["es_nuevo"] = df["puesto_previo"].isna().astype(float)
    # Un título nuevo no tiene movimiento; 0 es "no se movió", que es lo que
    # corresponde. La variable `es_nuevo` se encarga de distinguirlo.
    df["delta_puesto"] = (df["puesto_previo"] - df["puesto"]).fillna(0.0)
    df["es_serie"] = (df["categoria"].astype(str) == "TV").astype(float)
    df["semanas_en_top10"] = pd.to_numeric(
        df["semanas_en_top10"], errors="coerce"
    ).fillna(1.0)

    # El objetivo: ¿está en el Top 10 de ESE país la semana siguiente?
    presente = set(zip(df["pais"], df["titulo"], df["i"]))
    ultima = df["i"].max()
    df = df[df["i"] < ultima].copy()
    df["objetivo"] = [
        (p, t, i + 1) in presente
        for p, t, i in zip(df["pais"], df["titulo"], df["i"])
    ]

    for col in VARIABLES:
        df[col] = df[col].astype(float)
    df["objetivo"] = df["objetivo"].astype(float)
    return df[VARIABLES + ["objetivo", "semana", "pais", "titulo"]]


def _estandarizar(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centrar y escalar. Sin esto, IRLS sobre `paises` (0–93) y `es_serie`
    (0–1) en la misma matriz converge mal y los errores estándar salen feos.
    """
    medias = X.mean(axis=0)
    desvios = X.std(axis=0)
    desvios[desvios == 0] = 1.0
    return (X - medias) / desvios, medias, desvios


def ajustar(X: np.ndarray, y: np.ndarray, iteraciones: int = 25) -> dict:
    """Logística por IRLS. Devuelve coeficientes, errores estándar y p-valores.

    El bloque de `beta` arranca en cero, que para una logística es un punto
    de partida seguro: la verosimilitud es cóncava, así que hay un solo
    óptimo y no depende de dónde se empiece.
    """
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])          # la constante primero
    beta = np.zeros(k + 1)

    for _ in range(iteraciones):
        eta = Xd @ beta
        p = 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))
        W = p * (1 - p)
        # Un peso en cero vuelve singular al Hessiano. Pasa cuando el modelo
        # está segurísimo de un caso; el piso lo evita sin mover el ajuste.
        W = np.clip(W, 1e-10, None)
        z = eta + (y - p) / W
        XtW = Xd.T * W
        H = XtW @ Xd
        try:
            beta_nuevo = np.linalg.solve(H, XtW @ z)
        except np.linalg.LinAlgError:
            log.warning("Hessiano singular; corto el ajuste")
            break
        if np.max(np.abs(beta_nuevo - beta)) < 1e-8:
            beta = beta_nuevo
            break
        beta = beta_nuevo

    eta = Xd @ beta
    p = 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))
    W = np.clip(p * (1 - p), 1e-10, None)
    # `pinv` y no `inv`: si entrara una columna casi colineal, `inv` corta
    # todo con "Singular matrix" y no queda ni un coeficiente. La
    # pseudo-inversa devuelve lo estimable y deja los errores estándar
    # enormes en lo que no lo es, que es la señal correcta.
    cov = np.linalg.pinv((Xd.T * W) @ Xd)
    errores = np.sqrt(np.diag(cov))
    wald = beta / errores
    # p-valor de dos colas a partir de la normal. `erfc` está en numpy, así
    # que no hace falta scipy para esto.
    import math
    pvals = np.array([math.erfc(abs(zz) / math.sqrt(2)) for zz in wald])
    return {"beta": beta, "errores": errores, "wald": wald, "p": pvals}


def _auc(y: np.ndarray, p: np.ndarray) -> float:
    """AUC-ROC por el estadístico de Mann-Whitney, con empates promediados."""
    orden = np.argsort(p, kind="mergesort")
    rangos = np.empty(len(p), dtype=float)
    pr = p[orden]
    i = 0
    while i < len(pr):
        j = i
        while j + 1 < len(pr) and pr[j + 1] == pr[i]:
            j += 1
        rangos[orden[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    n1 = float(y.sum())
    n0 = float(len(y) - n1)
    if n1 == 0 or n0 == 0:
        return float("nan")
    return (rangos[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0)


def diagnosticos(y: np.ndarray, p: np.ndarray, k: int, corte: float = 0.5) -> dict:
    """Todo lo que hace falta para defender el modelo en una entrevista."""
    base = float(y.mean())
    pred = (p >= corte).astype(float)

    vp = float(((pred == 1) & (y == 1)).sum())
    fp = float(((pred == 1) & (y == 0)).sum())
    vn = float(((pred == 0) & (y == 0)).sum())
    fn = float(((pred == 0) & (y == 1)).sum())

    precision = vp / (vp + fp) if vp + fp else float("nan")
    recall = vp / (vp + fn) if vp + fn else float("nan")
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else float("nan"))

    eps = 1e-12
    pc = np.clip(p, eps, 1 - eps)
    ll = float(np.sum(y * np.log(pc) + (1 - y) * np.log(1 - pc)))
    # El modelo nulo: predecir siempre la tasa base.
    bc = min(max(base, eps), 1 - eps)
    ll0 = float(np.sum(y * np.log(bc) + (1 - y) * np.log(1 - bc)))

    # Calibración: ¿cuando dice 80%, pasa el 80% de las veces?
    bordes = np.arange(0, 1.01, 0.1)
    tramos = []
    for a, b in zip(bordes[:-1], bordes[1:]):
        m = (p >= a) & (p < b if b < 1 else p <= b)
        if m.sum() >= 30:
            tramos.append({
                "desde": round(float(a), 2), "hasta": round(float(b), 2),
                "predicho": round(float(p[m].mean()), 4),
                "observado": round(float(y[m].mean()), 4),
                "casos": int(m.sum()),
            })

    return {
        "casos": int(len(y)),
        "tasa_base": round(base, 4),
        "accuracy": round(float((pred == y).mean()), 4),
        # La comparación honesta: un modelo que dice siempre la clase
        # mayoritaria ya acierta `max(base, 1-base)`. Sin esto, "acierto el
        # 72%" no quiere decir nada.
        "accuracy_tonta": round(max(base, 1 - base), 4),
        "auc": round(_auc(y, p), 4),
        "brier": round(float(np.mean((p - y) ** 2)), 4),
        "brier_tonto": round(float(np.mean((base - y) ** 2)), 4),
        "mcfadden_r2": round(1 - ll / ll0, 4) if ll0 else float("nan"),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "matriz": {"vp": int(vp), "fp": int(fp), "vn": int(vn), "fn": int(fn)},
        "calibracion": tramos,
        "log_verosimilitud": round(ll, 2),
        "aic": round(2 * (k + 1) - 2 * ll, 2),
    }


def preparar_ultima(ranking: pd.DataFrame) -> pd.DataFrame:
    """Las variables de la ÚLTIMA semana, que todavía no tiene resultado.

    `preparar` descarta esa semana a propósito, porque no existe el t+1
    contra el cual medirla. Pero es justamente la que hay que predecir: son
    los títulos que están hoy en el Top 10 y de los que todavía no se sabe
    si siguen. Es la predicción que después se puntúa sola cuando Netflix
    publica el martes siguiente.
    """
    if ranking.empty:
        return pd.DataFrame()
    semanas = sorted(ranking["semana"].unique())
    if len(semanas) < 2:
        return pd.DataFrame()
    # Alcanza con las dos últimas: una para el puesto previo, otra para hoy.
    recorte = ranking[ranking["semana"].isin(semanas[-2:])].copy()
    # `preparar` tira la última; se la devolvemos corriendo el truco de
    # pedirle que trate la anteúltima como si fuera el final.
    con_objetivo = preparar(recorte)
    if con_objetivo.empty:
        return pd.DataFrame()
    # Lo anterior dio la ANTEÚLTIMA. Para la última hay que rehacerlo
    # mirando sólo hacia atrás.
    df = recorte.copy()
    df["pais"] = df["pais"].astype(str)
    df["titulo"] = df["titulo"].astype(str)
    hoy, ayer = semanas[-1], semanas[-2]
    actual = df[df["semana"] == hoy].copy()
    previo = df[df["semana"] == ayer][["pais", "titulo", "puesto"]].rename(
        columns={"puesto": "puesto_previo"}
    )
    actual = actual.merge(previo, on=["pais", "titulo"], how="left")
    alcance = (
        actual.groupby("titulo", observed=True)["pais"]
        .nunique().rename("paises").reset_index()
    )
    actual = actual.merge(alcance, on="titulo", how="left")
    actual["es_nuevo"] = actual["puesto_previo"].isna().astype(float)
    actual["delta_puesto"] = (
        actual["puesto_previo"] - actual["puesto"]
    ).fillna(0.0)
    actual["es_serie"] = (actual["categoria"].astype(str) == "TV").astype(float)
    actual["semanas_en_top10"] = pd.to_numeric(
        actual["semanas_en_top10"], errors="coerce"
    ).fillna(1.0)
    for col in VARIABLES:
        actual[col] = actual[col].astype(float)
    # Ojo: `puesto` YA está en VARIABLES. Pedirlo de nuevo acá
    # devolvía la columna duplicada y `predecir` reventaba con
    # "operands could not be broadcast": 7 columnas contra 6 medias.
    return actual[VARIABLES + ["semana", "pais", "titulo", "categoria"]]


def predecir(modelo: dict, df: pd.DataFrame) -> np.ndarray:
    """Aplica un modelo ya entrenado. No reajusta nada."""
    if not modelo or df.empty:
        return np.array([])
    usables = modelo["variables"]
    medias = np.array(modelo["medias"], dtype=float)
    desvios = np.array(modelo["desvios"], dtype=float)
    beta = np.array(modelo["beta"], dtype=float)
    X = (df[usables].to_numpy(dtype=float) - medias) / desvios
    eta = beta[0] + X @ beta[1:]
    return 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))


def entrenar(ranking: pd.DataFrame, semanas_prueba: int = SEMANAS_DE_PRUEBA) -> dict:
    """Entrena, valida fuera de tiempo y devuelve todo junto."""
    casos = preparar(ranking)
    if casos.empty:
        return {}

    semanas = sorted(casos["semana"].unique())
    if len(semanas) <= semanas_prueba + 10:
        semanas_prueba = max(1, len(semanas) // 5)
    corte = semanas[-semanas_prueba]

    entrena = casos[casos["semana"] < corte]
    prueba = casos[casos["semana"] >= corte]

    # Una variable constante en el tramo de entrenamiento no es estimable:
    # su columna estandarizada queda en ceros y vuelve singular al Hessiano.
    # Pasa de verdad, no sólo en los tests — basta con filtrar el tablero a
    # sólo películas para que `es_serie` sea constante. Se saca y se dice
    # cuál se sacó, en vez de devolver un modelo que no se pudo ajustar.
    usables = [v for v in VARIABLES if entrena[v].nunique() > 1]
    descartadas = [v for v in VARIABLES if v not in usables]
    if not usables:
        return {}

    Xe = entrena[usables].to_numpy(dtype=float)
    ye = entrena["objetivo"].to_numpy(dtype=float)
    Xe_z, medias, desvios = _estandarizar(Xe)
    ajuste = ajustar(Xe_z, ye)

    def probabilidad(df: pd.DataFrame) -> np.ndarray:
        X = (df[usables].to_numpy(dtype=float) - medias) / desvios
        eta = ajuste["beta"][0] + X @ ajuste["beta"][1:]
        return 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))

    pe = probabilidad(entrena)
    pp = probabilidad(prueba)
    yp = prueba["objetivo"].to_numpy(dtype=float)

    coeficientes = []
    for i, nombre in enumerate(["(constante)"] + usables):
        coeficientes.append({
            "variable": nombre,
            "coef": round(float(ajuste["beta"][i]), 4),
            # Odds ratio por un desvío estándar, que es lo interpretable
            # cuando las variables están estandarizadas.
            "odds": round(float(np.exp(ajuste["beta"][i])), 4),
            "error": round(float(ajuste["errores"][i]), 4),
            "wald_z": round(float(ajuste["wald"][i]), 3),
            "p": float(ajuste["p"][i]),
            "significativo": bool(ajuste["p"][i] < 0.05),
        })

    # Cómo le fue semana por semana en el tramo de prueba. Es el tablero de
    # aciertos: no alcanza con un número global, porque un modelo puede
    # promediar bien y haber fallado feo en semanas concretas — y esas son
    # justo las que alguien va a querer mirar.
    prueba_con_p = prueba.assign(p=pp)
    historial = []
    for semana, g in prueba_con_p.groupby("semana", observed=True):
        acertados = ((g["p"] >= 0.5).astype(float) == g["objetivo"]).sum()
        historial.append({
            "semana": str(pd.Timestamp(semana).date()),
            "casos": int(len(g)),
            "aciertos": int(acertados),
            "accuracy": round(float(acertados / len(g)), 4),
            "tasa_base": round(float(g["objetivo"].mean()), 4),
        })

    return {
        "variables": usables,
        "historial": historial,
        "descartadas": descartadas,
        "medias": [float(x) for x in medias],
        "desvios": [float(x) for x in desvios],
        "beta": [float(x) for x in ajuste["beta"]],
        "coeficientes": coeficientes,
        "entrenamiento": {
            "semanas": int(len(semanas) - semanas_prueba),
            "desde": str(pd.Timestamp(semanas[0]).date()),
            "hasta": str(pd.Timestamp(corte).date()),
            **diagnosticos(ye, pe, len(usables)),
        },
        "prueba": {
            "semanas": int(semanas_prueba),
            "desde": str(pd.Timestamp(corte).date()),
            "hasta": str(pd.Timestamp(semanas[-1]).date()),
            **diagnosticos(yp, pp, len(usables)),
        },
    }


def guardar(modelo: dict) -> None:
    destino = config.PROCESSED_DIR / "modelo.json"
    destino.write_text(
        json.dumps(modelo, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log.info("Modelo guardado en %s", destino)


def cargar(ruta: Path | None = None) -> dict:
    """El modelo entrenado. Sin `ruta`, el que viaja en el bundle.

    La app le pasa la ruta que resolvió `datos_remotos`: si el dato vino del
    paquete publicado, el modelo tiene que ser el que se entrenó con ese dato.
    """
    ruta = ruta or config.PROCESSED_DIR / "modelo.json"
    if not ruta.exists():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ranking = pd.read_parquet(config.RANKING_PARQUET)
    modelo = entrenar(ranking)
    guardar(modelo)
    pr = modelo["prueba"]
    print(f"\nFuera de tiempo ({pr['semanas']} semanas, {pr['casos']:,} casos)")
    print(f"  accuracy {pr['accuracy']:.1%}  (modelo tonto: {pr['accuracy_tonta']:.1%})")
    print(f"  AUC {pr['auc']:.4f}   Brier {pr['brier']:.4f}   "
          f"pseudo-R2 {pr['mcfadden_r2']:.4f}")
