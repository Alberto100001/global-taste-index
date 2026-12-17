"""La vista de las doce preguntas.

**El riesgo de esto no es técnico, es de tono.** La audiencia son
directores y headhunters: si parece un juego de celular, juega en contra.
Por eso no hay animaciones de premio, ni sonidos, ni rachas, ni puntajes
con estrellas. Es el mismo lenguaje visual que el resto del tablero, y la
recompensa de cada pregunta es el dato, no el acierto.

**Por qué existe igual.** A la gente se le pegan las cosas con las que se
equivocó. Alguien que apuesta a que Japón está cerca del promedio y
descubre que es el país más distinto del mundo se lleva ese número puesto;
leerlo en una tabla no consigue eso.

**La correcta no viaja al navegador antes de tiempo.** Las opciones se
dibujan como botones sin pista de cuál es cuál; la comparación la hace el
servidor cuando la persona responde. No es una defensa seria contra nadie
que quiera hacer trampa —y no hace falta que lo sea— pero evita que la
respuesta esté a la vista en el HTML de quien sólo abre el inspector.
"""

from __future__ import annotations

import pandas as pd
from shiny import module, reactive, render, ui

from src import metrics, trivia
from src.i18n import t


@module.ui
def trivia_ui():
    return ui.div(ui.output_ui("panel"), class_="triv")


@module.server
def trivia_server(input, output, session, datos, ranking_sin_filtro,
                  mercado, lang, destino, activa):

    # `tanda` es la semilla; cambiarla reparte seis preguntas nuevas.
    tanda = reactive.value(0)
    indice = reactive.value(-1)          # -1 = portada del juego
    elegida = reactive.value(None)       # qué botón apretó, o None
    aciertos = reactive.value(0)

    @reactive.calc
    def contexto() -> dict:
        """Se calcula una vez por sesión: recorre todo el histórico."""
        ranking = datos()[0]
        gusto = ranking_sin_filtro()
        if ranking.empty:
            return {}
        return trivia.contexto(
            ranking, metrics.ranking_paises_por_gusto(gusto), mercado(),
            titulos=datos()[2],
        )

    @reactive.calc
    def preguntas() -> list[dict]:
        ctx = contexto()
        if not ctx:
            return []
        return trivia.generar(ctx, lang(), semilla=tanda())

    @reactive.effect
    @reactive.event(input.empezar)
    def _arrancar():
        indice.set(0)
        elegida.set(None)
        aciertos.set(0)

    @reactive.effect
    @reactive.event(input.otra_vez)
    def _de_nuevo():
        with reactive.isolate():
            tanda.set(tanda() + 1)
        indice.set(0)
        elegida.set(None)
        aciertos.set(0)

    @reactive.effect
    @reactive.event(input.siguiente)
    def _avanzar():
        with reactive.isolate():
            indice.set(indice() + 1)
        elegida.set(None)

    # Un efecto por opción: Shiny necesita ids fijos, y cuatro botones
    # nombrados es más simple que un id dinámico que hay que registrar y
    # dar de baja en cada pregunta.
    def _responder(n: int):
        @reactive.effect
        @reactive.event(getattr(input, f"op{n}"))
        def _():
            with reactive.isolate():
                if elegida() is not None:
                    return                      # ya contestó esta
                qs = preguntas()
                i = indice()
                if not (0 <= i < len(qs)):
                    return
                elegida.set(n)
                if n == qs[i]["correcta"]:
                    aciertos.set(aciertos() + 1)
        return _

    for _n in range(4):
        _responder(_n)

    @reactive.effect
    @reactive.event(input.ir_donde)
    def _ir_a_donde_vive():
        with reactive.isolate():
            qs = preguntas()
            i = indice()
            if 0 <= i < len(qs):
                destino.set((qs[i]["donde"], input.ir_donde()))

    @render.ui
    def panel():
        lg = lang()
        qs = preguntas()
        if not qs:
            return ui.div(ui.p(t("triv_sin_preguntas", lg)), class_="triv-vacio")

        i = indice()
        if i < 0:
            return _portada(lg, len(qs))
        if i >= len(qs):
            return _final(lg, aciertos(), len(qs))
        return _pregunta(lg, qs[i], i, len(qs), elegida())


def _portada(lg: str, total: int) -> ui.Tag:
    return ui.div(
        ui.div(t("triv_rotulo", lg), class_="triv-rotulo"),
        ui.h1(t("triv_titulo", lg), class_="triv-titulo"),
        ui.p(t("triv_bajada", lg), class_="triv-bajada"),
        ui.input_action_button("empezar", t("triv_empezar", lg),
                               class_="btn triv-btn-principal"),
        class_="triv-portada",
    )


def _pregunta(lg: str, q: dict, i: int, total: int, elegida) -> ui.Tag:
    contestada = elegida is not None
    opciones = []
    for n, texto in enumerate(q["opciones"]):
        clase = "triv-op"
        if contestada:
            if n == q["correcta"]:
                clase += " triv-op-buena"
            elif n == elegida:
                clase += " triv-op-mala"
            else:
                clase += " triv-op-gris"
        opciones.append(
            ui.input_action_button(f"op{n}", texto, class_=f"btn {clase}")
        )
    # Los botones que esta pregunta no usa tienen que existir igual, o
    # Shiny pierde el handler cuando una pregunta de tres opciones va
    # seguida de una de cuatro.
    for n in range(len(q["opciones"]), 4):
        opciones.append(
            ui.input_action_button(f"op{n}", "", class_="btn triv-op-oculta")
        )

    pie = None
    if contestada:
        bien = elegida == q["correcta"]
        pie = ui.div(
            ui.div(
                t("triv_bien" if bien else "triv_mal", lg),
                class_=f"triv-veredicto {'triv-bien' if bien else 'triv-mal'}",
            ),
            ui.p(ui.HTML(q["dato"]), class_="triv-dato"),
            ui.div(
                ui.input_action_button(
                    "ir_donde", t(f"triv_ir_{q['donde']}", lg),
                    class_="btn triv-btn-link",
                ),
                ui.input_action_button(
                    "siguiente",
                    t("triv_siguiente" if i + 1 < total
                      else "triv_ver_resultado", lg),
                    class_="btn triv-btn-principal",
                ),
                class_="triv-acciones",
            ),
            class_="triv-respuesta",
        )

    return ui.div(
        ui.div(
            ui.div(t("triv_progreso", lg, n=i + 1, total=total),
                   class_="triv-progreso"),
            ui.div(
                ui.div(class_="triv-barra-relleno",
                       style=f"width:{(i + 1) / total * 100:.0f}%"),
                class_="triv-barra",
            ),
            class_="triv-cabecera",
        ),
        ui.h2(q["pregunta"], class_="triv-pregunta"),
        ui.div(*opciones, class_="triv-opciones"),
        pie,
        class_="triv-caja",
    )


def _cierre(aciertos: int, total: int) -> str:
    """Qué frase corresponde a ese puntaje.

    Está separada para poder testearla: el texto de «la mitad» salía con
    4 de 6, que son dos tercios. Un cierre que le dice a alguien algo falso
    sobre su propio puntaje tira abajo la confianza en todo lo demás, que
    es justo lo que esta pantalla viene a construir.
    """
    if total <= 0:
        return "triv_final_pocas"
    if aciertos == total:
        return "triv_final_todo"
    if aciertos * 3 >= total * 2:          # dos tercios o más
        return "triv_final_casi"
    if aciertos * 2 >= total:              # la mitad o más
        return "triv_final_medio"
    return "triv_final_pocas"


def _final(lg: str, aciertos: int, total: int) -> ui.Tag:
    cierre = _cierre(aciertos, total)
    return ui.div(
        ui.div(t("triv_final_tit", lg, aciertos=aciertos, total=total),
               class_="triv-marcador"),
        ui.p(t(cierre, lg), class_="triv-cierre"),
        ui.input_action_button("otra_vez", t("triv_otra_vez", lg),
                               class_="btn triv-btn-principal"),
        class_="triv-final",
    )
