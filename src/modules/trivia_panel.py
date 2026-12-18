"""La vista de las doce preguntas.

**El riesgo de esto no es técnico, es de tono.** La audiencia son
directores y headhunters: si parece un juego de celular, juega en contra.
No hay sonidos, ni confeti, ni estrellas, ni vidas que se pierden. La
recompensa de cada pregunta sigue siendo el dato, no el acierto.

**Pero sin nada de juego tampoco era un juego.** Alberto lo pidió el
2026-12-18: "a la trivia puedes ponerle dibujos, cosas que sean más para
gaming". Lo que entró es lo que un tablero puede sostener sin romper el
tono: un dibujo por tema de pregunta, las opciones rotuladas A/B/C/D como
en cualquier cuestionario, una fila de doce casilleros que se van pintando
—que es además el único lugar donde se ve *en qué* se equivocó uno—, la
racha cuando hay dos seguidas y un marcador final con su anillo. Todo con
el mismo trazo fino y el mismo color que el resto; ningún dibujo es una
imagen externa, así que no hay un archivo más que mantener ni una request
más en producción.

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
    # Qué pasó con cada pregunta, en orden: True acierto, False error. Es lo
    # que pinta los casilleros de arriba y lo que calcula la racha.
    historial = reactive.value([])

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
        historial.set([])

    @reactive.effect
    @reactive.event(input.otra_vez)
    def _de_nuevo():
        with reactive.isolate():
            tanda.set(tanda() + 1)
        indice.set(0)
        elegida.set(None)
        aciertos.set(0)
        historial.set([])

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
                bien = n == qs[i]["correcta"]
                if bien:
                    aciertos.set(aciertos() + 1)
                historial.set(historial() + [bien])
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
        return _pregunta(lg, qs[i], i, len(qs), elegida(), historial())


# --------------------------------------------------------------------- #
# Los dibujos
#
# Inline y no archivos: un `.svg` en `www/` es un archivo más que mantener,
# una request más en producción y una cosa más que se puede quedar atrás
# cuando el tablero cambia de color. Estos heredan `currentColor`, así que
# siguen al tema claro/oscuro sin tocar nada.
# --------------------------------------------------------------------- #
_TRAZOS = {
    "mundo": ('<circle cx="12" cy="12" r="9"/>'
              '<ellipse cx="12" cy="12" rx="4" ry="9"/>'
              '<path d="M3.2 9h17.6M3.2 15h17.6"/>'),
    "claqueta": ('<rect x="3" y="7" width="18" height="13" rx="1.5"/>'
                 '<path d="M3 11.5h18M8 7l-3 4.5M13 7l-3 4.5M18 7l-3 4.5"/>'),
    "podio": ('<path d="M9 20V9h6v11M3 20v-6h6M15 14h6v6M2 20h20"/>'),
    "barras": ('<path d="M3 20h18M6 20v-6M10.5 20V8M15 20v-9M19.5 20V5"/>'),
    "corona": ('<path d="M4 18h16M4 18L2.8 6.6l5.4 4L12 4l3.8 6.6 5.4-4L20 18"/>'),
    "reloj": ('<circle cx="12" cy="12" r="9"/><path d="M12 6.5V12l3.5 2.2"/>'),
    "gemelos": ('<circle cx="9" cy="12" r="6"/><circle cx="15" cy="12" r="6"/>'),
    "porcion": ('<circle cx="12" cy="12" r="9"/>'
                '<path d="M12 3a9 9 0 0 1 7.8 13.5L12 12Z"/>'),
    "chispa": ('<path d="M13.5 2 5 13.5h5.5L9.5 22 19 10.5h-5.5z"/>'),
    "medalla": ('<circle cx="12" cy="15" r="6"/>'
                '<path d="M8.5 9.6 6 2h12l-2.5 7.6"/>'),
}


def _svg(nombre: str, clase: str = "triv-icono") -> ui.Tag:
    """Un dibujo de 24×24, trazo fino, del color que herede."""
    trazo = _TRAZOS.get(nombre, _TRAZOS["mundo"])
    return ui.HTML(
        f'<svg class="{clase}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{trazo}</svg>'
    )


def _casilleros(total: int, hechas: list, actual: int) -> ui.Tag:
    """La fila de doce.

    Reemplaza a la barra de progreso lisa, que decía cuánto falta y nada
    más. Ésta dice además cuántas van bien y —lo que la barra no podía—
    *en cuál* se erró, que es la única parte del juego que alguien quiere
    volver a mirar al final.
    """
    casillas = []
    for n in range(total):
        clase = "triv-casilla"
        if n < len(hechas):
            clase += " triv-casilla-bien" if hechas[n] else " triv-casilla-mal"
        if n == actual:
            clase += " triv-casilla-aca"
        casillas.append(ui.div(class_=clase))
    return ui.div(*casillas, class_="triv-casilleros")


def _racha(hechas: list) -> int:
    """Cuántas seguidas lleva bien, contando desde la última."""
    n = 0
    for bien in reversed(hechas):
        if not bien:
            break
        n += 1
    return n


def _portada(lg: str, total: int) -> ui.Tag:
    return ui.div(
        ui.div(_svg("chispa", "triv-icono-portada"), class_="triv-emblema"),
        ui.div(t("triv_rotulo", lg), class_="triv-rotulo"),
        ui.h1(t("triv_titulo", lg), class_="triv-titulo"),
        ui.p(t("triv_bajada", lg), class_="triv-bajada"),
        ui.div(
            *[ui.div(class_="triv-casilla") for _ in range(total)],
            class_="triv-casilleros triv-casilleros-portada",
        ),
        ui.input_action_button("empezar", t("triv_empezar", lg),
                               class_="btn triv-btn-principal"),
        class_="triv-portada",
    )


_LETRAS = ("A", "B", "C", "D")


def _pregunta(lg: str, q: dict, i: int, total: int, elegida,
              hechas: list | None = None) -> ui.Tag:
    hechas = list(hechas or [])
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
            ui.input_action_button(
                f"op{n}",
                # La letra adelante: es lo que hace que una lista de cuatro
                # frases se lea como opciones de un cuestionario y no como
                # cuatro botones sueltos.
                ui.TagList(ui.span(_LETRAS[n], class_="triv-letra"),
                           ui.span(texto, class_="triv-op-texto")),
                class_=f"btn {clase}",
            )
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
                _svg("chispa" if bien else "reloj", "triv-icono-veredicto"),
                ui.span(t("triv_bien" if bien else "triv_mal", lg)),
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

    racha = _racha(hechas)
    return ui.div(
        ui.div(
            ui.div(
                ui.div(t("triv_progreso", lg, n=i + 1, total=total),
                       class_="triv-progreso"),
                # La racha aparece recién con dos seguidas: con una sola no
                # es una racha, es un acierto.
                (ui.div(_svg("chispa", "triv-icono-racha"),
                        ui.span(t("triv_racha", lg, n=racha)),
                        class_="triv-racha") if racha >= 2 else None),
                class_="triv-cabecera-linea",
            ),
            _casilleros(total, hechas, i),
            class_="triv-cabecera",
        ),
        ui.div(
            ui.div(_svg(q.get("icono", "mundo")), class_="triv-chapa"),
            ui.h2(q["pregunta"], class_="triv-pregunta"),
            class_="triv-enunciado",
        ),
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


def _anillo(aciertos: int, total: int) -> ui.Tag:
    """El marcador, dibujado.

    Un número sobre otro no dice de un vistazo si eso estuvo bien. El arco
    sí: se ve cuánto del círculo se llenó antes de leer la cifra.
    """
    vuelta = 2 * 3.14159265 * 52.0
    hecho = vuelta * (aciertos / total if total else 0)
    return ui.HTML(
        f'''<svg class="triv-anillo" viewBox="0 0 120 120" aria-hidden="true">
  <circle cx="60" cy="60" r="52" fill="none" stroke="currentColor"
          stroke-width="8" opacity=".18"/>
  <circle cx="60" cy="60" r="52" fill="none" stroke="currentColor"
          stroke-width="8" stroke-linecap="round"
          stroke-dasharray="{hecho:.1f} {vuelta - hecho:.1f}"
          transform="rotate(-90 60 60)"/>
</svg>'''
    )


def _final(lg: str, aciertos: int, total: int) -> ui.Tag:
    cierre = _cierre(aciertos, total)
    return ui.div(
        ui.div(
            ui.div(
                _anillo(aciertos, total),
                ui.div(
                    ui.div(f"{aciertos}", class_="triv-anillo-n"),
                    ui.div(f"/ {total}", class_="triv-anillo-de"),
                    class_="triv-anillo-centro",
                ),
                class_="triv-anillo-caja",
            ),
            ui.div(
                ui.div(_svg("medalla", "triv-icono-medalla"),
                       class_="triv-emblema"),
                ui.div(t("triv_final_tit", lg, aciertos=aciertos, total=total),
                       class_="triv-marcador"),
                ui.p(t(cierre, lg), class_="triv-cierre"),
                ui.input_action_button("otra_vez", t("triv_otra_vez", lg),
                                       class_="btn triv-btn-principal"),
                class_="triv-final-texto",
            ),
            class_="triv-final-fila",
        ),
        class_="triv-final",
    )
