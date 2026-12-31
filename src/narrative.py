"""Resumen ejecutivo: hallazgos, viñetas y la capa opcional con Gemini.

Dos caminos que producen **la misma estructura**:

* `vinetas()` — reglas deterministas sobre los agregados. Es el camino por
  defecto y el respaldo ante cualquier falla.
* `redactar_llm()` + `vinetas_de_texto()` — Gemini redacta a partir del mismo
  diccionario de hallazgos, y el markdown que devuelve se parsea a la misma
  forma para que el panel se vea igual en los dos modos.

Regla que no se negocia: **el modelo nunca ve datos crudos ni calcula nada.**
Recibe un diccionario de números ya calculados y sólo elige cómo contarlos. Así
cada cifra del resumen es trazable al parquet, y el modelo no puede inventar
una que no exista.
"""
from __future__ import annotations

import logging
import re
import unicodedata

import pandas as pd

from src import config, metrics
from src.i18n import pais_label, t

log = logging.getLogger(__name__)

FUENTE_REGLAS = "reglas"
FUENTE_LLM = "llm"

# Dónde mandar al lector según de qué hable la viñeta.
ACTO_AHORA, ACTO_GUSTO, ACTO_TITULOS = "tab_ahora", "tab_gusto", "tab_titulos"


def _plural(n: int, singular: str, plural: str) -> str:
    """"1 país", "10 países".

    El resumen escribía "en el Top 10 de 1 países". Con un número al lado, una
    concordancia rota hace dudar del número.
    """
    return singular if abs(int(n)) == 1 else plural


def _dec(valor, lang: str, decimales: int = 2, signo: bool = False) -> str:
    """Número con la coma decimal del idioma activo.

    Sin esto, el resumen escribía "0.81" en medio de un tablero que en todas
    las demás cifras muestra "0,81". Es chico y se nota.
    """
    if valor is None or pd.isna(valor):
        return "—"
    texto = metrics._miles(abs(float(valor)), decimales, lang)
    if signo:
        return ("+" if float(valor) >= 0 else "−") + texto
    return ("−" if float(valor) < 0 else "") + texto


# --------------------------------------------------------------------------- #
# Hallazgos: los números que después se narran
# --------------------------------------------------------------------------- #
def hallazgos(
    ranking: pd.DataFrame,
    glob: pd.DataFrame,
    titulos: pd.DataFrame,
    lang: str = "es",
    mundo: pd.DataFrame | None = None,
) -> dict:
    """Agrega el filtro activo a un puñado de números.

    `mundo` es la misma ventana sin filtro de país. El filtro elige de qué
    mercados se habla; el índice y la pregunta "¿viajó?" se contestan siempre
    contra todos. Sin `mundo`, se asume que `ranking` ya es el mundo.

    Esto es lo único que ve el modelo. Todo lo que no esté acá, no puede
    aparecer en el resumen.
    """
    if ranking.empty:
        return {"vacio": True}

    if mundo is None or mundo.empty:
        mundo = ranking

    h: dict = {"vacio": False}
    ultima = ranking["semana"].max()
    h["semana"] = str(ultima.date())
    h["paises"] = int(ranking["pais"].nunique())
    h["semanas"] = int(ranking["semana"].nunique())
    h["titulos"] = int(ranking["titulo"].nunique())

    # --- El título más extendido de la última semana ----------------------
    foto = ranking[ranking["semana"] == ultima]
    if not foto.empty:
        # El desempate vive en metrics: la banda de apertura y esta viñeta
        # afirman el mismo hecho, y antes cada una lo resolvía a su manera y
        # nombraba un título distinto para la misma cifra.
        lider = metrics.lider_de_la_semana(ranking, ultima)
        if lider:
            h["lider"] = {k: lider[k] for k in ("titulo", "paises", "de", "alcance")}
        # Los que fueron #1 en un solo país. Se cuentan las dos listas que
        # publica Netflix, películas y series.
        numeros_uno = foto[foto["puesto"] == 1]
        conteo_uno = numeros_uno.groupby("titulo", observed=True)["pais"].nunique()
        h["lideres_distintos"] = int(len(conteo_uno))
        solitarios = conteo_uno[conteo_uno == 1].index
        h["lideres_de_un_pais"] = int(len(solitarios))
        # Ser #1 en un solo país no es no haber viajado: la mitad de ellos
        # está en el Top 10 de cinco países o más. No viajó el que no entró
        # al Top 10 de ningún otro, y eso se mira contra el mundo entero.
        foto_mundo = mundo[mundo["semana"] == ultima]
        alcance_mundo = foto_mundo.groupby("titulo", observed=True)["pais"].nunique()
        h["lideres_que_no_viajan"] = int(
            (alcance_mundo.reindex(solitarios).fillna(0) <= 1).sum()
        )

    # --- El índice de gusto, que es la métrica propia ---------------------
    por_pais = metrics.ranking_paises_por_gusto(ranking, mundo)
    if not por_pais.empty:
        arriba = por_pais.iloc[0]
        abajo = por_pais.iloc[-1]
        h["gusto"] = {
            "promedio": round(float(por_pais["indice_local"].mean()), 4),
            "mas_propio": {
                "pais": pais_label(arriba["pais"], lang),
                "indice": round(float(arriba["indice_local"]), 4),
            },
            "mas_global": {
                "pais": pais_label(abajo["pais"], lang),
                "indice": round(float(abajo["indice_local"]), 4),
            },
            "paises_comparables": int(len(por_pais)),
            # Con un filtro de mercados, los extremos son los de la selección
            # y la frase lo tiene que decir: Brasil es el más propio de LATAM,
            # no del mundo.
            "recortado": bool(ranking["pais"].nunique() < mundo["pais"].nunique()),
        }

        # Cuánto se movió: primera mitad del período contra la segunda.
        evolucion = metrics.indice_gusto_local(ranking, mundo)
        if evolucion["semana"].nunique() >= 4:
            corte = evolucion["semana"].median()
            antes = evolucion[evolucion["semana"] <= corte]["indice_local"].mean()
            despues = evolucion[evolucion["semana"] > corte]["indice_local"].mean()
            h["gusto"]["deriva"] = round(float(despues - antes), 4)

    # --- Permanencia -------------------------------------------------------
    perm = metrics.permanencia(ranking)
    if not perm.empty:
        # El ancla tiene que haber durado Y viajado: un título que aguantó
        # medio año en el Top 10 de un solo país es una rareza local, no un
        # fenómeno, y como titular miente por omisión. Si ninguno llega al
        # piso de países, no hay ancla y la viñeta no sale.
        viajados = perm[perm["paises"] >= config.SENAL_PAISES_ANCLA]
        if not viajados.empty:
            ancla = viajados.iloc[0]
            h["ancla"] = {
                "titulo": str(ancla["titulo"]),
                "semanas": int(ancla["semanas"]),
                "paises": int(ancla["paises"]),
            }
        h["titulos_de_una_semana"] = int((perm["semanas"] == 1).sum())
        h["proporcion_efimeros"] = round(
            float((perm["semanas"] == 1).mean()), 4
        )

    # --- Magnitudes globales ----------------------------------------------
    if not glob.empty:
        semana_glob = glob[glob["semana"] == glob["semana"].max()]
        if not semana_glob.empty:
            h["horas_semana"] = int(semana_glob["horas_vistas"].sum(skipna=True))
            # La misma medida que ordena el gráfico de al lado: por horas el
            # texto coronaba a un título y las barras a otro.
            medida = metrics.medida_de_volumen(semana_glob)
            tope = semana_glob.sort_values(medida, ascending=False).iloc[0]
            h["mas_visto"] = {
                "titulo": str(tope["titulo"]),
                "vistas": int(tope["vistas"]) if medida == "vistas" else None,
                "horas": int(tope["horas_vistas"]) if pd.notna(tope["horas_vistas"]) else None,
            }

    # --- Cuota local -------------------------------------------------------
    cuota = metrics.cuota_local(ranking, titulos)
    if not cuota.empty:
        tope = cuota.iloc[0]
        h["cuota_local"] = {
            "pais": pais_label(tope["pais"], lang),
            "porcentaje": round(float(tope["cuota_local"]), 2),
            "n": int(tope["cubiertos"]),
        }

    # --- Calidad del dato --------------------------------------------------
    h["cobertura"] = round(
        metrics.cobertura_enriquecimiento(ranking, titulos), 2
    )
    return h


# --------------------------------------------------------------------------- #
# Viñetas por reglas
# --------------------------------------------------------------------------- #
def _volumen(mas_visto: dict | None, lang: str) -> str:
    """"20,9 M de vistas" o, en semanas sin ese dato, "77,5 M de horas"."""
    for clave, es, en in (("vistas", "vistas", "views"), ("horas", "horas", "hours")):
        valor = (mas_visto or {}).get(clave)
        if valor:
            cifra = metrics.fmt_compacto(valor, lang)
            return f"{cifra} de {es}" if lang == "es" else f"{cifra} {en}"
    return ""


def _escala(gusto: dict, lang: str = "es", de_quien: str = "") -> str:
    """La referencia del índice, para que la cifra signifique algo.

    "0,502" no le dice nada a quien lo ve por primera vez. La escala que
    sirve es la observada, no el 0–1 teórico: ningún país llega a 1 ni baja
    de 0,39, así que leer 0,502 contra el 1 hace parecer parejo a todo el
    mundo cuando no lo es.

    `de_quien` es el país del que habla la viñeta. Cuando ese país **es** uno
    de los extremos —y en estas dos viñetas siempre lo es— nombrar el rango
    entero lo repite: "Japón... 0,866, de 0,396 (Serbia) a 0,866 (Japón)".
    Así que se da el extremo contrario, que es lo que aporta: contra qué se
    lo compara.

    Devuelve "" si faltan los extremos: antes de inventar una referencia, no
    poner ninguna.
    """
    arriba, abajo = gusto.get("mas_propio"), gusto.get("mas_global")
    if not arriba or not abajo:
        return ""
    if _dec(abajo["indice"], lang, 3) == _dec(arriba["indice"], lang, 3):
        return ""                      # un solo país comparable
    es = lang == "es"
    if de_quien and de_quien == arriba["pais"]:
        otro, val = abajo["pais"], _dec(abajo["indice"], lang, 3)
    elif de_quien and de_quien == abajo["pais"]:
        otro, val = arriba["pais"], _dec(arriba["indice"], lang, 3)
    else:
        lo = _dec(abajo["indice"], lang, 3)
        hi = _dec(arriba["indice"], lang, 3)
        return (f", de {lo} ({abajo['pais']}) a {hi} ({arriba['pais']})"
                if es else
                f", from {lo} ({abajo['pais']}) to {hi} ({arriba['pais']})")
    return (f"; en el otro extremo, {otro} con {val}"
            if es else
            f"; at the other end, {otro} at {val}")


def vinetas(h: dict, lang: str = "es") -> dict[str, list[dict]]:
    """Dos listas de viñetas cortas, cada una con su puntero de pestaña.

    Una señal sin casos no se inventa: simplemente no aparece.

    Cada viñeta lleva `texto` —el hallazgo, que es un hecho medido— y
    `implicancia` —qué decisión toca, que es una lectura—. Los focus groups
    pidieron esa segunda línea en el Round 1 y la repitieron en el 3, el 4 y
    el 5: *"es la diferencia entre un hallazgo y una conclusión"*. Van
    separadas a propósito: el hecho se defiende con el dato, la lectura se
    discute, y quien lee tiene que poder ver cuál es cuál.
    """
    mejor: list[dict] = []
    alerta: list[dict] = []
    if h.get("vacio"):
        return {"mejor": mejor, "alerta": alerta}

    es = lang == "es"
    recortado = bool((h.get("gusto") or {}).get("recortado"))
    elegidos = " elegidos" if recortado else ""

    # El mismo título aparecía en tres viñetas seguidas: el que llegó a más
    # países, el más visto y el que domina la semana. Es una noticia, no tres.
    # Si domina, se dice en "para mirar con cuidado" y no se repite acá; y si
    # además fue lo más visto, las horas van en la misma frase.
    lider = h.get("lider")
    mas_visto = h.get("mas_visto")
    domina = bool(lider and lider["alcance"] >= config.SENAL_ALCANCE_GLOBAL)
    horas_del_lider = ""
    volumen = _volumen(mas_visto, lang)
    if lider and volumen and mas_visto["titulo"] == lider["titulo"]:
        horas_del_lider = (
            f" También fue lo más visto, con {volumen}." if es else
            f" It was also the most-watched, with {volumen}."
        )
        mas_visto = None
    if lider and not domina:
        pct = _dec(lider["alcance"] * 100, lang, 0)
        mejor.append({
            "acto": ACTO_AHORA,
            "texto": (
                f"**{lider['titulo']}** entró al Top 10 de {lider['paises']} de "
                f"{lider['de']} países{elegidos} ({pct}%).{horas_del_lider}"
                if es else
                f"**{lider['titulo']}** charted in {lider['paises']} of "
                f"{lider['de']}{' selected' if recortado else ''} countries "
                f"({pct}%).{horas_del_lider}"
            ),
            "implicancia": (
                "Con un título ocupando casi todos los mercados, la ventana de "
                "lanzamiento de la semana ya está tomada."
                if es else
                "With one title filling almost every market, this week's "
                "release window is already taken."
            ),
        })

    if mas_visto and volumen:
        nombre = metrics.sin_gritar(mas_visto["titulo"])
        mejor.append({
            "acto": ACTO_AHORA,
            "texto": (
                f"Lo más visto de la semana fue **{nombre}**, "
                f"con {volumen}."
                if es else
                f"The week's most-watched was **{nombre}**, "
                f"with {volumen}."
            ),
            "implicancia": (
                "Es volumen, no alcance: sirve para dimensionar la demanda, no "
                "para saber en cuántos mercados pegó."
                if es else
                "This is volume, not reach: it sizes demand, it does not say in "
                "how many markets it landed."
            ),
        })

    gusto = h.get("gusto") or {}
    entre = ("Entre los mercados elegidos, " if es else
             "Among the selected markets, ") if recortado else ""
    if gusto.get("mas_propio"):
        p = gusto["mas_propio"]
        # "0,866 sobre 1" no dice nada: nadie sabe si 0,866 es mucho. La
        # escala que importa no es la teórica sino la observada, y los dos
        # extremos ya están calculados acá al lado.
        mejor.append({
            "acto": ACTO_GUSTO,
            "texto": (
                f"{entre}**{p['pais']}** es el país con el gusto más propio: "
                f"{_dec(p['indice'], lang, 3)}{_escala(gusto, lang, p['pais'])}."
                if es else
                f"{entre}**{p['pais']}** has the most distinctive taste: "
                f"{_dec(p['indice'], lang, 3)}{_escala(gusto, lang, p['pais'])}."
            ),
            "implicancia": (
                # Ser el más propio de un grupo chico no alcanza para decir
                # que no se programa con catálogo global: Brasil lo es en
                # LATAM y está por debajo del promedio del mundo.
                ("De los elegidos, es donde más rinde mirar catálogo propio "
                 "antes que repetir la lista global."
                 if es else
                 "Of the ones selected, it is where own catalogue is most "
                 "worth a look before repeating the global list.")
                if recortado else
                ("Un mercado así no se programa con el catálogo global: lo "
                 "que funciona ahí hay que comprarlo o producirlo cerca."
                 if es else
                 "A market like this is not programmed from the global "
                 "catalogue: what works there has to be bought or made "
                 "nearby.")
            ),
        })

    ancla = h.get("ancla")
    if ancla and ancla["semanas"] >= config.SENAL_SEMANAS_ANCLA:
        mejor.append({
            "acto": ACTO_TITULOS,
            "texto": (
                f"**{ancla['titulo']}** aguantó {ancla['semanas']} semanas en el "
                f"Top 10 de {ancla['paises']} {_plural(ancla['paises'], 'país', 'países')}."
                if es else
                f"**{ancla['titulo']}** held on for {ancla['semanas']} weeks in "
                f"{ancla['paises']} {_plural(ancla['paises'], 'country', 'countries')}'"
                f" Top 10."
            ),
            "implicancia": (
                "Un título que aguanta es inventario que no hay que reponer: "
                "libera presupuesto de adquisición para el resto del mes."
                if es else
                "A title that holds is inventory you do not have to replace: it "
                "frees acquisition budget for the rest of the month."
            ),
        })

    cuota = h.get("cuota_local")
    if cuota:
        mejor.append({
            "acto": ACTO_GUSTO,
            "texto": (
                f"En **{cuota['pais']}**, el {_dec(cuota['porcentaje'], lang, 1)}% "
                f"del Top 10 es contenido del propio país."
                if es else
                f"In **{cuota['pais']}**, {_dec(cuota['porcentaje'], lang, 1)}% "
                f"of the Top 10 is home-grown."
            ),
            "implicancia": (
                "Es cuánta pantalla gana la producción local: si baja, la "
                "inversión local está perdiendo lugar frente al catálogo "
                "global."
                if es else
                "This is how much screen local production wins: if it falls, "
                "local investment is losing ground to the global catalogue."
            ),
        })

    # --- Para mirar con cuidado -------------------------------------------
    if domina:
        pct = _dec(lider["alcance"] * 100, lang, 0)
        alerta.append({
            "acto": ACTO_AHORA,
            "texto": (
                f"**{lider['titulo']}** domina la semana: está en el Top 10 de "
                f"{lider['paises']} de {lider['de']} países{elegidos} "
                f"({pct}%).{horas_del_lider}"
                if es else
                f"**{lider['titulo']}** dominates the week: it is in the Top 10 "
                f"of {lider['paises']} of {lider['de']}"
                f"{' selected' if recortado else ''} countries "
                f"({pct}%).{horas_del_lider}"
            ),
            "implicancia": (
                "Una semana definida por un solo título mueve los promedios del "
                "período: conviene mirar el resto sin esa semana."
                if es else
                "A week defined by a single title drags the period's averages: "
                "worth looking at the rest without it."
            ),
        })

    if h.get("lideres_que_no_viajan"):
        n = h["lideres_que_no_viajan"]
        total = h.get("lideres_distintos", n)
        alerta.append({
            "acto": ACTO_AHORA,
            "texto": (
                f"{n} de {total} títulos que llegaron al #1 "
                f"{_plural(n, 'no entró', 'no entraron')} al Top 10 de "
                f"ningún otro país: "
                f"{_plural(n, 'es un éxito que no viaja', 'son éxitos que no viajan')}."
                if es else
                f"{n} of {total} titles that reached #1 charted in no other "
                f"country's Top 10: {_plural(n, 'a hit that does', 'hits that do')}"
                f" not travel."
            ),
            "implicancia": (
                "Son títulos con techo: rinden donde se produjeron y no "
                "justifican una campaña regional."
                if es else
                "These have a ceiling: they pay off where they were made and do "
                "not justify a regional campaign."
            ),
        })

    if gusto.get("mas_global"):
        p = gusto["mas_global"]
        alerta.append({
            "acto": ACTO_GUSTO,
            "texto": (
                f"{entre}**{p['pais']}** es el que menos se despega de lo global "
                f"({_dec(p['indice'], lang, 3)}{_escala(gusto, lang, p['pais'])})."
                if es else
                f"{entre}**{p['pais']}** drifts least from the global list "
                f"({_dec(p['indice'], lang, 3)}{_escala(gusto, lang, p['pais'])})."
            ),
            "implicancia": (
                "Se puede programar con catálogo global, pero es también el "
                "mercado más expuesto si un competidor compra lo mismo."
                if es else
                "It can be programmed from the global catalogue, but it is "
                "also the most exposed if a competitor buys the same titles."
            ),
        })

    deriva = gusto.get("deriva")
    if deriva is not None and abs(deriva) >= 0.01:
        sube = deriva > 0
        alerta.append({
            "acto": ACTO_GUSTO,
            "texto": (
                f"El gusto propio {'subió' if sube else 'bajó'} "
                f"{_dec(abs(deriva), lang, 3)} entre la primera y la segunda "
                f"mitad del período."
                if es else
                f"Own taste {'rose' if sube else 'fell'} "
                f"{_dec(abs(deriva), lang, 3)} between the first and second "
                f"half of the period."
            ),
            "implicancia": (
                "Si la tendencia sigue, cambia el mix de compra: más catálogo "
                "local si sube, más global si baja."
                if es else
                "If the trend holds, the buying mix changes: more local "
                "catalogue if it rises, more global if it falls."
            ),
        })

    efimeros = h.get("proporcion_efimeros")
    if efimeros is not None and efimeros >= 0.5:
        alerta.append({
            "acto": ACTO_TITULOS,
            "texto": (
                f"El {_dec(efimeros * 100, lang, 0)}% de los títulos aparece una "
                f"sola semana y no vuelve."
                if es else
                f"{_dec(efimeros * 100, lang, 0)}% of titles show up for one "
                f"week and never return."
            ),
            "implicancia": (
                "Buena parte del catálogo no deja huella: ese costo por semana "
                "en pantalla es el que hay que mirar antes de renovar."
                if es else
                "A good part of the catalogue leaves no trace: that cost per "
                "week on screen is what to check before renewing."
            ),
        })

    cobertura = h.get("cobertura")
    if cobertura is not None and cobertura < config.SENAL_COBERTURA_MINIMA:
        alerta.append({
            "acto": ACTO_TITULOS,
            "texto": (
                f"Sólo el {_dec(cobertura, lang, 1)}% de las filas tiene género "
                f"conocido: las lecturas por género se apoyan en esa parte."
                if es else
                f"Only {_dec(cobertura, lang, 1)}% of rows have a known genre: "
                f"genre readings rest on that subset."
            ),
            "implicancia": (
                "Antes de decidir por género, tener presente que la lectura se "
                "apoya en esa fracción y no en el catálogo entero."
                if es else
                "Before deciding by genre, keep in mind the reading rests on "
                "that fraction, not the whole catalogue."
            ),
        })

    return {"mejor": mejor, "alerta": alerta}


def redactar_reglas(h: dict, lang: str = "es") -> str:
    """El mismo contenido que `vinetas()`, en markdown.

    Es lo que se le muestra al modelo como ejemplo de salida y lo que se usa
    si el parseo de su respuesta falla.
    """
    grupos = vinetas(h, lang)
    partes = []
    if grupos["mejor"]:
        partes.append(f"**{t('narrativa_mejor', lang)}**")
        partes += [f"- {v['texto']}" for v in grupos["mejor"]]
    if grupos["alerta"]:
        partes.append(f"\n**{t('narrativa_alerta', lang)}**")
        partes += [f"- {v['texto']}" for v in grupos["alerta"]]
    return "\n".join(partes)


# --------------------------------------------------------------------------- #
# Capa con Gemini
# --------------------------------------------------------------------------- #
_SISTEMA = {
    "es": (
        "Sos analista de datos y escribís para directores y gerentes que tienen "
        "dos minutos. Recibís un JSON con agregados ya calculados sobre el Top 10 "
        "de Netflix por país.\n\n"
        "Devolvé EXACTAMENTE dos listas de viñetas, con estos encabezados en "
        "negrita:\n"
        "**LO MÁS NOTABLE:** y **PARA MIRAR CON CUIDADO:**\n\n"
        "Reglas:\n"
        "- Entre 3 y 5 viñetas por lista. Una sola idea cada una.\n"
        "- Usá SOLO los números del JSON. No calcules, no estimes, no agregues "
        "contexto de tu conocimiento previo.\n"
        "- Negrita para el nombre propio que importa en cada viñeta.\n"
        "- Cerrá cada viñeta con el puntero a la pestaña entre paréntesis: "
        "(ver Qué se está viendo), (ver Gusto global y gusto local) o "
        "(ver Vida de los títulos).\n"
        "- Decimales con coma.\n"
        "- Sin preámbulo y sin cierre. Empezá directamente con "
        "**LO MÁS NOTABLE:**."
    ),
    "en": (
        "You are a data analyst writing for directors and managers who have two "
        "minutes. You receive a JSON of pre-computed aggregates over Netflix's "
        "Top 10 by country.\n\n"
        "Return EXACTLY two bullet lists, with these bold headings:\n"
        "**MOST NOTABLE:** and **WORTH A CLOSER LOOK:**\n\n"
        "Rules:\n"
        "- Between 3 and 5 bullets per list. One idea each.\n"
        "- Use ONLY the numbers in the JSON. Do not compute, estimate, or add "
        "context from prior knowledge.\n"
        "- Bold the proper noun that matters in each bullet.\n"
        "- End each bullet with a tab pointer in parentheses: "
        "(see What's being watched), (see Global taste and local taste) or "
        "(see The life of a title).\n"
        "- No preamble, no closing remarks. Start directly with "
        "**MOST NOTABLE:**."
    ),
}


def _sin_acentos(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in plano if not unicodedata.combining(c))


def _acto_de(fragmento: str, lang: str) -> str | None:
    """Mapea el '(ver Vida de los títulos)' del modelo a su clave de pestaña."""
    limpio = _sin_acentos(fragmento)
    for clave in (ACTO_AHORA, ACTO_GUSTO, ACTO_TITULOS):
        if _sin_acentos(t(clave, lang)) in limpio:
            return clave
    return None


_PUNTERO = re.compile(r"\(\s*(?:ver|see)\s+([^)]{3,60})\)\s*\.?\s*$", re.IGNORECASE)
_VINETA = re.compile(r"^\s*[-*•]\s+(.*\S)\s*$")


def vinetas_de_texto(texto: str, lang: str = "es") -> dict[str, list[dict]] | None:
    """Convierte el markdown de Gemini a la misma forma que `vinetas()`.

    Así el panel se ve igual con reglas o con IA. Sin esto, prender el switch
    cambiaba el diseño entero y el puntero quedaba como texto suelto.

    Devuelve None si el texto no tiene la forma esperada; ahí el panel muestra
    el markdown tal cual, en vez de inventar una estructura.
    """
    if not texto:
        return None

    titulos = {
        "mejor": t("narrativa_mejor", lang).lower(),
        "alerta": t("narrativa_alerta", lang).lower(),
    }
    grupos: dict[str, list[dict]] = {"mejor": [], "alerta": []}
    actual: str | None = None

    for linea in texto.splitlines():
        desnuda = linea.strip().strip("*_# ").rstrip(":").lower()
        if desnuda in titulos.values():
            actual = next(k for k, v in titulos.items() if v == desnuda)
            continue
        if actual is None:
            continue
        m = _VINETA.match(linea)
        if not m:
            continue
        cuerpo = m.group(1)
        acto = None
        puntero = _PUNTERO.search(cuerpo)
        if puntero:
            acto = _acto_de(puntero.group(1), lang)
            if acto:
                cuerpo = cuerpo[: puntero.start()].rstrip().rstrip(".")
        grupos[actual].append({"texto": cuerpo, "acto": acto or ACTO_TITULOS})

    if not grupos["mejor"] and not grupos["alerta"]:
        return None
    return grupos


# Sobrecarga o límite de tasa: esperar y repetir tiene sentido. Un 400 o un 403
# no se arreglan reintentando.
_CODIGOS_REINTENTABLES = frozenset({408, 429, 500, 502, 503, 504})


def _vale_reintentar(exc: Exception) -> bool:
    codigo = getattr(exc, "code", None)
    if isinstance(codigo, int):
        return codigo in _CODIGOS_REINTENTABLES
    return isinstance(exc, (TimeoutError, ConnectionError))


def _quedo_cortado(respuesta) -> bool:
    """True si el modelo se quedó sin presupuesto antes de terminar.

    El SDK expone el motivo como enum o como string según la versión, así que
    se compara por nombre en lugar de importar el enum.
    """
    try:
        motivo = respuesta.candidates[0].finish_reason
    except (AttributeError, IndexError, TypeError):
        return False
    return "MAX_TOKENS" in str(getattr(motivo, "name", motivo) or "").upper()


def redactar_llm(h: dict, lang: str = "es") -> tuple[str, str]:
    """Pide el resumen a Gemini. Devuelve (texto, fuente).

    Cualquier problema — sin key, red caída, respuesta vacía o cortada — cae a
    las reglas en vez de dejar el panel vacío o a medias.
    """
    if h.get("vacio") or not config.ia_disponible():
        return redactar_reglas(h, lang), FUENTE_REGLAS

    try:
        import json
        import time

        from google import genai
        from google.genai import types

        cliente = genai.Client(api_key=config.GEMINI_API_KEY)
        pedido = dict(
            model=config.GEMINI_MODEL,
            contents=json.dumps(h, ensure_ascii=False, indent=2),
            config=types.GenerateContentConfig(
                system_instruction=_SISTEMA.get(lang, _SISTEMA["es"]),
                # El tope se comparte entre el razonamiento y la respuesta. Con
                # un presupuesto chico el resumen sale cortado en la primera
                # viñeta y el corte no se nota, porque `response.text` devuelve
                # igual lo que alcanzó a escribir.
                max_output_tokens=config.GEMINI_MAX_TOKENS,
                thinking_config=types.ThinkingConfig(
                    thinking_level=config.GEMINI_THINKING_LEVEL
                ),
            ),
        )

        # Un 503 del lado de Google es transitorio y ya lo vimos en vivo: sin
        # reintento, prender el switch delante de alguien cae a reglas sin
        # explicación.
        respuesta = None
        for intento in range(3):
            try:
                respuesta = cliente.models.generate_content(**pedido)
                break
            except Exception as exc:  # noqa: BLE001
                if intento == 2 or not _vale_reintentar(exc):
                    raise
                log.info("Gemini respondió %s; reintento %d de 2",
                         getattr(exc, "code", type(exc).__name__), intento + 1)
                time.sleep(1.5 * (intento + 1))

        texto = (respuesta.text or "").strip()
        if not texto:
            log.warning("Gemini devolvió texto vacío; se usan reglas")
            return redactar_reglas(h, lang), FUENTE_REGLAS
        # Un resumen cortado a la mitad es peor que el de reglas: se lee como
        # completo y no lo está.
        if _quedo_cortado(respuesta):
            log.warning("Gemini se quedó sin tokens; se usan reglas")
            return redactar_reglas(h, lang), FUENTE_REGLAS
        return texto, FUENTE_LLM

    except Exception as exc:  # noqa: BLE001 - la demo nunca se queda muda
        log.warning("Narrativa con Gemini falló (%s); se usan reglas",
                    type(exc).__name__)
        return redactar_reglas(h, lang), FUENTE_REGLAS


def redactar(h: dict, lang: str = "es", usar_llm: bool = False) -> tuple[str, str]:
    """Punto de entrada único. Devuelve (texto markdown, fuente)."""
    if usar_llm and config.ia_disponible():
        return redactar_llm(h, lang)
    return redactar_reglas(h, lang), FUENTE_REGLAS


def etiqueta_fuente(fuente: str, lang: str = "es") -> str:
    return t("fuente_llm" if fuente == FUENTE_LLM else "fuente_reglas", lang)
