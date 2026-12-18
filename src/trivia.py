"""Las preguntas de la trivia, generadas desde el dato.

**La regla.** Ninguna respuesta está escrita a mano. Cada generador mira
los mismos datos que el tablero y calcula cuál es la correcta en ese
momento. Si la semana que viene Japón deja de ser el país con el gusto más
propio, la pregunta cambia sola. Una trivia con respuestas fijas sobre
datos que se mueven empieza a mentir el día que los datos se mueven, y
nadie se entera.

**Por qué un generador puede devolver `None`.** Si el dato no alcanza para
una pregunta honesta —dos países separados por una milésima, una semana
sin suficientes observaciones— es mejor no hacerla. Preguntar algo que se
decide por ruido es peor que preguntar una cosa menos.

**Por qué las opciones se mezclan con semilla.** La correcta no puede caer
siempre en el mismo lugar, pero el orden tiene que ser reproducible para
poder testearlo. `random.Random(semilla)` da las dos cosas.

**El tono.** Cada pregunta cierra con el dato real y con dónde vive dentro
del tablero. Esto no es un juego de premios: es una forma de que un número
se pegue, que es algo que leer una tabla no consigue.
"""

from __future__ import annotations

import random

import pandas as pd

from src import metrics
from src.i18n import genero_label, pais_label, t

LATAM = ["Argentina", "Brazil", "Mexico", "Chile",
         "Colombia", "Peru", "Uruguay"]

# Cuántas preguntas ve alguien de una sentada. Seis: suficiente para que
# aparezca algo que sorprenda, poco para que un director no sienta que le
# hicieron perder el tiempo.
# Doce y no seis: con seis, dos tandas seguidas repetían casi todo, porque
# los generadores eran ocho. Ahora son catorce, así que cada tanda deja
# afuera un par y dos tandas seguidas no se parecen.
CUANTAS = 12


def _mezclar(opciones: list[str], correcta: int, rnd: random.Random):
    """Mezcla y devuelve dónde quedó la correcta."""
    pares = list(enumerate(opciones))
    rnd.shuffle(pares)
    nuevas = [o for _, o in pares]
    return nuevas, [i for i, (vieja, _) in enumerate(pares) if vieja == correcta][0]


def _pais_mas_propio(ctx, lang, rnd):
    g = ctx["gusto"]
    if len(g) < 8:
        return None
    correcto = str(g.iloc[0]["pais"])
    # Los señuelos salen de la mitad de abajo: tienen que estar claramente
    # equivocados, no a un pelo de ser ciertos.
    pozo = [str(p) for p in g.iloc[len(g) // 2:]["pais"]]
    señuelos = rnd.sample(pozo, 3)
    ops = [correcto] + señuelos
    ops, correcta = _mezclar([pais_label(p, lang) for p in ops], 0, rnd)
    return {
        "pregunta": t("triv_propio_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_propio_dato", lang,
                  pais=pais_label(correcto, lang),
                  v=metrics._miles(float(g.iloc[0]["indice_local"]), 3, lang),
                  total=metrics.fmt_entero(len(g), lang)),
        "donde": "tablero",
    }


def _pais_mas_global(ctx, lang, rnd):
    g = ctx["gusto"]
    if len(g) < 8:
        return None
    correcto = str(g.iloc[-1]["pais"])
    pozo = [str(p) for p in g.iloc[:len(g) // 2]["pais"]]
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar([pais_label(p, lang) for p in ops], 0, rnd)
    return {
        "pregunta": t("triv_global_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_global_dato", lang,
                  pais=pais_label(correcto, lang),
                  v=metrics._miles(float(g.iloc[-1]["indice_local"]), 3, lang)),
        "donde": "tablero",
    }


def _donde_cae_el_mercado(ctx, lang, rnd):
    """Dónde cae el mercado que la persona eligió, entre todos los países."""
    g = ctx["gusto"]
    pais = ctx["mercado"]
    if len(g) < 20 or pais not in set(g["pais"].astype(str)):
        return None
    pos = int(g.reset_index(drop=True)
               .index[g["pais"].astype(str).values == pais][0]) + 1
    n = len(g)
    tercio = n // 3
    if pos <= tercio:
        correcto = t("triv_banda_alta", lang)
    elif pos <= 2 * tercio:
        correcto = t("triv_banda_media", lang)
    else:
        correcto = t("triv_banda_baja", lang)
    todas = [t("triv_banda_alta", lang), t("triv_banda_media", lang),
             t("triv_banda_baja", lang)]
    ops, correcta = _mezclar(todas, todas.index(correcto), rnd)
    return {
        "pregunta": t("triv_banda_q", lang, pais=pais_label(pais, lang)),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_banda_dato", lang, pais=pais_label(pais, lang),
                  pos=metrics.fmt_entero(pos, lang),
                  total=metrics.fmt_entero(n, lang)),
        "donde": "tablero",
    }


def _cuantos_latam_sobre_el_promedio(ctx, lang, rnd):
    """La respuesta —ninguno— es el tipo de dato que no se olvida."""
    g = ctx["gusto"]
    presentes = [p for p in LATAM if p in set(g["pais"].astype(str))]
    if len(presentes) < 5:
        return None
    promedio = float(g["indice_local"].mean())
    sobre = sum(
        1 for p in presentes
        if float(g[g["pais"].astype(str) == p]["indice_local"].iloc[0]) > promedio
    )
    n = len(presentes)
    # Las opciones son números: se arman alrededor del correcto sin repetir.
    candidatos = sorted({0, n // 3, (2 * n) // 3, n, sobre})
    candidatos = [c for c in candidatos if c != sobre][:3] + [sobre]
    candidatos = sorted(set(candidatos))
    while len(candidatos) < 4:
        extra = rnd.randint(0, n)
        if extra not in candidatos:
            candidatos.append(extra)
    candidatos = sorted(candidatos)[:4]
    if sobre not in candidatos:
        candidatos[-1] = sobre
        candidatos = sorted(set(candidatos))
    textos = [metrics.fmt_entero(c, lang) for c in candidatos]
    ops, correcta = _mezclar(textos, candidatos.index(sobre), rnd)
    return {
        "pregunta": t("triv_latam_q", lang, total=metrics.fmt_entero(n, lang)),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_latam_dato", lang,
                  sobre=metrics.fmt_entero(sobre, lang),
                  total=metrics.fmt_entero(n, lang),
                  prom=metrics._miles(promedio, 3, lang)),
        "donde": "presentacion",
    }


def _titulo_de_la_semana(ctx, lang, rnd):
    """Cuál es el título que esta semana entró en más países."""
    alcance = ctx["alcance_semana"]
    if len(alcance) < 6:
        return None
    correcto = str(alcance.iloc[0]["titulo"])
    paises = int(alcance.iloc[0]["paises"])
    # Si el segundo está igual de extendido, la pregunta no tiene respuesta
    # única: mejor saltearla que presentar un empate como si no lo fuera.
    if int(alcance.iloc[1]["paises"]) >= paises:
        return None
    pozo = [str(x) for x in alcance.iloc[3:]["titulo"]]
    if len(pozo) < 3:
        return None
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar(ops, 0, rnd)
    return {
        "pregunta": t("triv_titulo_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_titulo_dato", lang, titulo=correcto,
                  paises=metrics.fmt_entero(paises, lang),
                  total=metrics.fmt_entero(int(ctx["paises_total"]), lang)),
        "donde": "tablero",
    }


def _momento_mas_global(ctx, lang, rnd):
    """El título que más cerca estuvo de ser número uno en todos lados."""
    cumbres = ctx["cumbres"]
    if len(cumbres) < 6:
        return None
    primero = cumbres.iloc[0]
    correcto = str(primero["titulo"])
    if int(cumbres.iloc[1]["paises"]) >= int(primero["paises"]):
        return None
    pozo = [str(x) for x in cumbres.iloc[3:]["titulo"] if str(x) != correcto]
    if len(pozo) < 3:
        return None
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar(ops, 0, rnd)
    return {
        "pregunta": t("triv_cumbre_q", lang),
        "opciones": ops,
        "correcta": correcta,
        # Barrer TODOS los países es el dato más fuerte que hay acá, y
        # escrito como «94 de 94» parece un error de cálculo. Se dice.
        "dato": t("triv_cumbre_pleno" if int(primero["paises"]) >= int(primero["de"])
                  else "triv_cumbre_dato", lang, titulo=correcto,
                  paises=metrics.fmt_entero(int(primero["paises"]), lang),
                  # El total de ESA semana, no el de hoy.
                  total=metrics.fmt_entero(int(primero["de"]), lang),
                  fecha=str(pd.Timestamp(primero["semana"]).date())),
        "donde": "presentacion",
    }


def _aguante_del_veterano(ctx, lang, rnd):
    """La pregunta del modelo, y la que más gente falla.

    Todo el mundo supone que un título viejo está por caerse. A igual
    puesto es al revés, y por bastante.
    """
    tabla = ctx["aguante"]
    if not tabla:
        return None
    puesto, viejo, nuevo = tabla
    correcto = round(viejo * 100)
    candidatos = sorted({correcto, 25, 50, max(10, round(nuevo * 100))})
    while len(candidatos) < 4:
        extra = rnd.choice([15, 35, 60, 70, 80])
        if extra not in candidatos and abs(extra - correcto) > 6:
            candidatos.append(extra)
    candidatos = sorted(candidatos)[:4]
    if correcto not in candidatos:
        candidatos[-1] = correcto
        candidatos = sorted(set(candidatos))
    textos = [metrics.fmt_pct(c, 0, lang) for c in candidatos]
    ops, correcta = _mezclar(textos, candidatos.index(correcto), rnd)
    return {
        "pregunta": t("triv_aguante_q", lang,
                      puesto=metrics.fmt_entero(puesto, lang)),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_aguante_dato", lang,
                  puesto=metrics.fmt_entero(puesto, lang),
                  viejo=metrics.fmt_pct(viejo * 100, 1, lang),
                  nuevo=metrics.fmt_pct(nuevo * 100, 1, lang)),
        "donde": "modelo",
    }


def _pelicula_o_serie(ctx, lang, rnd):
    """A igual puesto, ¿qué aguanta más en el Top 10?

    Se mide sobre el dato crudo a puesto fijo, no sobre el coeficiente del
    modelo, para que la respuesta se pueda comprobar con una tabla.
    """
    par = ctx["formato"]
    if not par:
        return None
    puesto, peli, serie = par
    gana_serie = serie > peli
    ops = [t("triv_formato_serie", lang), t("triv_formato_peli", lang)]
    ops, correcta = _mezclar(ops, 0 if gana_serie else 1, rnd)
    return {
        "pregunta": t("triv_formato_q", lang,
                      puesto=metrics.fmt_entero(puesto, lang)),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_formato_dato", lang,
                  puesto=metrics.fmt_entero(puesto, lang),
                  serie=metrics.fmt_pct(serie * 100, 1, lang),
                  peli=metrics.fmt_pct(peli * 100, 1, lang)),
        "donde": "modelo",
    }



# --------------------------------------------------------------------------- #
# Seis más, para que doce preguntas no sean las mismas ocho de siempre
# --------------------------------------------------------------------------- #
def _mercado_gemelo(ctx, lang, rnd):
    """Con qué país comparte catálogo el mercado elegido.

    Es la pregunta que un Country Manager hace de verdad: si dos mercados
    ven lo mismo, se negocian juntos.
    """
    gem, pais = ctx.get("gemelos"), ctx["mercado"]
    if gem is None or len(gem) < 6 or not pais:
        return None
    correcto = str(gem.iloc[0]["pais"])
    # Los señuelos salen de la mitad que menos se parece: claramente
    # equivocados, no a un pelo de ser ciertos.
    pozo = [str(x) for x in gem.iloc[len(gem) // 2:]["pais"]]
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar([pais_label(x, lang) for x in ops], 0, rnd)
    return {
        "pregunta": t("triv_gemelo_q", lang, pais=pais_label(pais, lang)),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_gemelo_dato", lang, pais=pais_label(pais, lang),
                  otro=pais_label(correcto, lang),
                  pct=metrics.fmt_pct(float(gem.iloc[0]["solapamiento"]), 1, lang)),
        "donde": "tablero",
    }


def _cuota_local(ctx, lang, rnd):
    """Qué parte del Top 10 de un mercado es contenido de ese mismo país."""
    cuota = ctx.get("cuota")
    if cuota is None or len(cuota) < 8:
        return None
    fila = cuota.iloc[0]
    correcto = str(fila["pais"])
    pozo = [str(x) for x in cuota.iloc[len(cuota) // 2:]["pais"]]
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar([pais_label(x, lang) for x in ops], 0, rnd)
    return {
        "pregunta": t("triv_cuota_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_cuota_dato", lang, pais=pais_label(correcto, lang),
                  pct=metrics.fmt_pct(float(fila["cuota_local"]), 1, lang)),
        "donde": "tablero",
    }


def _cuantos_paises(ctx, lang, rnd):
    """Cuántos países mide el tablero. La escala, que casi nadie registra."""
    total = ctx.get("paises_total") or 0
    if total < 10:
        return None
    # Señuelos a distancia suficiente para que no sea adivinar por un pelo.
    opciones = sorted({total, max(5, total // 2), total * 2, total + 35})
    if len(opciones) < 4:
        return None
    ops = [metrics.fmt_entero(x, lang) for x in opciones]
    correcta = opciones.index(total)
    ops, correcta = _mezclar(ops, correcta, rnd)
    return {
        "pregunta": t("triv_paises_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_paises_dato", lang, n=metrics.fmt_entero(total, lang)),
        "donde": "tablero",
    }


def _efimeros(ctx, lang, rnd):
    """Qué parte del catálogo aparece una semana y no vuelve."""
    ef = ctx.get("efimeros")
    if ef is None:
        return None
    real = round(float(ef) * 100)
    candidatos = sorted({real, max(5, real - 25), min(95, real + 25),
                         max(2, real - 45)})
    if len(candidatos) < 4:
        return None
    ops = [metrics.fmt_pct(x, 0, lang) for x in candidatos]
    correcta = candidatos.index(real)
    ops, correcta = _mezclar(ops, correcta, rnd)
    return {
        "pregunta": t("triv_efimeros_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_efimeros_dato", lang,
                  pct=metrics.fmt_pct(real, 0, lang)),
        "donde": "tablero",
    }


def _titulo_mas_semanas(ctx, lang, rnd):
    """El título que más aguantó en el Top 10, contando semanas."""
    perm = ctx.get("perm")
    if perm is None or len(perm) < 6:
        return None
    correcto = str(perm.iloc[0]["titulo"])
    # Un empate en el tope deja la pregunta sin respuesta única.
    if len(perm) > 1 and int(perm.iloc[0]["semanas"]) == int(perm.iloc[1]["semanas"]):
        return None
    pozo = [str(x) for x in perm.iloc[len(perm) // 2:]["titulo"]]
    if len(pozo) < 3:
        return None
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar(ops, 0, rnd)
    return {
        "pregunta": t("triv_veterano_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_veterano_dato", lang, titulo=correcto,
                  n=metrics.fmt_entero(int(perm.iloc[0]["semanas"]), lang)),
        "donde": "tablero",
    }


def _genero_mas_visto(ctx, lang, rnd):
    """El género que más aparece en los Top 10 del mundo."""
    gen = ctx.get("generos")
    if gen is None or len(gen) < 5:
        return None
    correcto = str(gen.index[0])
    if len(gen) > 1 and int(gen.iloc[0]) == int(gen.iloc[1]):
        return None
    pozo = [str(x) for x in gen.index[len(gen) // 2:]]
    if len(pozo) < 3:
        return None
    ops = [correcto] + rnd.sample(pozo, 3)
    ops, correcta = _mezclar([genero_label(x, lang) for x in ops], 0, rnd)
    return {
        "pregunta": t("triv_genero_q", lang),
        "opciones": ops,
        "correcta": correcta,
        "dato": t("triv_genero_dato", lang, genero=genero_label(correcto, lang),
                  pct=metrics.fmt_pct(
                      100.0 * float(gen.iloc[0]) / float(gen.sum()), 1, lang)),
        "donde": "tablero",
    }


# Qué dibujo le toca a cada pregunta.
#
# Alberto, el 2026-12-18: "a la trivia puedes ponerle dibujos, cosas que sean
# más para gaming". El riesgo que este archivo ya tenía anotado sigue en pie
# —la audiencia son directores y headhunters, y un juego de celular juega en
# contra— así que los dibujos son los del mismo sistema visual que el resto:
# trazo fino, un solo color, nada de relleno. Lo que aportan es que cada
# pregunta se reconozca de un vistazo por su tema, que es lo que hace que una
# tanda de doce no se sienta un formulario.
ICONOS = {
    "_pelicula_o_serie": "claqueta",
    "_pais_mas_propio": "mundo",
    "_pais_mas_global": "mundo",
    "_donde_cae_el_mercado": "podio",
    "_cuantos_latam_sobre_el_promedio": "barras",
    "_titulo_de_la_semana": "corona",
    "_momento_mas_global": "reloj",
    "_aguante_del_veterano": "reloj",
    "_mercado_gemelo": "gemelos",
    "_cuota_local": "porcion",
    "_cuantos_paises": "mundo",
    "_efimeros": "chispa",
    "_titulo_mas_semanas": "corona",
    "_genero_mas_visto": "claqueta",
}


GENERADORES = [
    _pelicula_o_serie,
    _pais_mas_propio,
    _pais_mas_global,
    _donde_cae_el_mercado,
    _cuantos_latam_sobre_el_promedio,
    _titulo_de_la_semana,
    _momento_mas_global,
    _aguante_del_veterano,
    _mercado_gemelo,
    _cuota_local,
    _cuantos_paises,
    _efimeros,
    _titulo_mas_semanas,
    _genero_mas_visto,
]


def contexto(ranking: pd.DataFrame, gusto: pd.DataFrame, mercado: str,
             titulos: pd.DataFrame | None = None) -> dict:
    """Todo lo que los generadores necesitan, calculado una sola vez."""
    ctx = {
        "gusto": gusto,
        "mercado": mercado,
        "ranking": ranking,
        "titulos": titulos if titulos is not None else pd.DataFrame(),
        "paises_total": int(ranking["pais"].nunique()) if not ranking.empty else 0,
        "alcance_semana": pd.DataFrame(columns=["titulo", "paises"]),
        "cumbres": pd.DataFrame(columns=["titulo", "semana", "paises"]),
        "aguante": None,
    }
    if ranking.empty:
        return ctx

    ultima = ranking["semana"].max()
    sem = ranking[ranking["semana"] == ultima]
    ctx["alcance_semana"] = (
        sem.groupby("titulo", observed=True)["pais"].nunique()
        .rename("paises").reset_index()
        .sort_values("paises", ascending=False).reset_index(drop=True)
    )

    # Los momentos en que un título fue número uno en más países a la vez.
    # Cuántos países tenían datos en cada semana. Hace falta porque el
    # padrón cambia: «número uno en 94 países» contra un total de 93, que
    # es el de hoy, sería un absurdo impreso en pantalla.
    por_semana = ranking.groupby("semana", observed=True)["pais"].nunique()

    primeros = ranking[ranking["puesto"] == 1]
    if not primeros.empty:
        cumbres = (
            primeros.groupby(["semana", "titulo"], observed=True)["pais"]
            .nunique().rename("paises").reset_index()
        )
        # Un título que llegó al tope en dos semanas seguidas aparecía como
        # un empate consigo mismo y hacía abortar la pregunta. Se queda su
        # mejor semana y después se compara entre títulos distintos.
        cumbres = (
            cumbres.sort_values("paises", ascending=False)
            .drop_duplicates(subset="titulo", keep="first")
            .reset_index(drop=True)
        )
        cumbres["de"] = cumbres["semana"].map(por_semana).astype("Int64")
        ctx["cumbres"] = cumbres

    # El aguante a igual puesto: veteranos contra recién llegados. Se mide
    # sobre el dato, no sobre el modelo, para que la cifra sea comprobable
    # con una tabla y no dependa de que alguien crea en la regresión.
    ctx["aguante"] = _medir_aguante(ranking)
    ctx["formato"] = _medir_formato(ranking)

    # --- Lo que piden los seis generadores nuevos -------------------------
    if mercado:
        ctx["gemelos"] = metrics.mercados_gemelos(ranking, mercado)

    perm = metrics.permanencia(ranking)
    if not perm.empty:
        ctx["perm"] = perm.sort_values("semanas", ascending=False).reset_index(
            drop=True
        )
        # Qué parte del catálogo aparece una vez y no vuelve.
        ctx["efimeros"] = float((perm["semanas"] == 1).mean())

    titulos = ctx.get("titulos")
    if titulos is not None and not titulos.empty:
        cuota = metrics.cuota_local(ranking, titulos)
        if not cuota.empty:
            ctx["cuota"] = cuota.sort_values(
                "cuota_local", ascending=False
            ).reset_index(drop=True)
        if "genero_principal" in titulos.columns:
            cruce = ranking.merge(
                titulos[["titulo", "genero_principal"]].drop_duplicates("titulo"),
                on="titulo", how="left",
            ).dropna(subset=["genero_principal"])
            if not cruce.empty:
                ctx["generos"] = cruce["genero_principal"].value_counts()
    return ctx


def _medir_formato(ranking: pd.DataFrame, puesto: int = 5):
    """Chance de seguir en un puesto fijo, por formato."""
    if "categoria" not in ranking.columns:
        return None
    df = ranking[["semana", "pais", "titulo", "puesto", "categoria"]].copy()
    df["pais"] = df["pais"].astype(str)
    df["titulo"] = df["titulo"].astype(str)
    semanas = sorted(df["semana"].unique())
    if len(semanas) < 20:
        return None
    pos = {s: i for i, s in enumerate(semanas)}
    df["i"] = df["semana"].map(pos)
    presente = set(zip(df["pais"], df["titulo"], df["i"]))
    caso = df[(df["puesto"] == puesto) & (df["i"] < df["i"].max())].copy()
    if caso.empty:
        return None
    caso["sigue"] = [
        (p, ti, i + 1) in presente
        for p, ti, i in zip(caso["pais"], caso["titulo"], caso["i"])
    ]
    cat = caso["categoria"].astype(str)
    pelis, series = caso[cat == "Films"]["sigue"], caso[cat == "TV"]["sigue"]
    if len(pelis) < 200 or len(series) < 200:
        return None
    a, b = float(pelis.mean()), float(series.mean())
    # Si la diferencia es de menos de tres puntos, la pregunta se decide por
    # ruido: mejor no hacerla.
    if abs(a - b) < 0.03:
        return None
    return puesto, a, b


def _medir_aguante(ranking: pd.DataFrame, puesto: int = 7):
    """Chance de seguir una semana más, en un puesto fijo, según antigüedad."""
    df = ranking[["semana", "pais", "titulo", "puesto", "semanas_en_top10"]].copy()
    df["pais"] = df["pais"].astype(str)
    df["titulo"] = df["titulo"].astype(str)
    semanas = sorted(df["semana"].unique())
    if len(semanas) < 20:
        return None
    pos = {s: i for i, s in enumerate(semanas)}
    df["i"] = df["semana"].map(pos)
    presente = set(zip(df["pais"], df["titulo"], df["i"]))
    ult = df["i"].max()
    caso = df[(df["puesto"] == puesto) & (df["i"] < ult)].copy()
    if caso.empty:
        return None
    caso["sigue"] = [
        (p, ti, i + 1) in presente
        for p, ti, i in zip(caso["pais"], caso["titulo"], caso["i"])
    ]
    edad = pd.to_numeric(caso["semanas_en_top10"], errors="coerce").fillna(1)
    veteranos = caso[edad >= 17]["sigue"]
    nuevos = caso[edad <= 1]["sigue"]
    if len(veteranos) < 200 or len(nuevos) < 200:
        return None
    return puesto, float(veteranos.mean()), float(nuevos.mean())


def generar(ctx: dict, lang: str = "es", semilla: int = 0) -> list[dict]:
    """Hasta `CUANTAS` preguntas, en orden mezclado y reproducible."""
    rnd = random.Random(semilla)
    orden = list(GENERADORES)
    rnd.shuffle(orden)
    preguntas = []
    for gen in orden:
        if len(preguntas) >= CUANTAS:
            break
        try:
            q = gen(ctx, lang, rnd)
        except Exception:                          # noqa: BLE001
            # Una pregunta que no se puede armar se saltea. Tirar la trivia
            # entera porque un generador falló sería peor.
            continue
        if q:
            q.setdefault("icono", ICONOS.get(gen.__name__, "mundo"))
            preguntas.append(q)
    return preguntas
