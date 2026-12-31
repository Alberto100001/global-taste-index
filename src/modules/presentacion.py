"""Módulo Shiny: el tablero contado como presentación.

Nueve láminas con el mismo dato que el tablero, no una copia exportada. Cada
titular se arma con las cifras del filtro activo, así que cambiar el período,
el mercado o el idioma reescribe la presentación entera. Es la diferencia
entre una presentación que se actualiza y una que se rehace a mano cada
semana —y la segunda, a las tres semanas, nadie la rehace.

## Por qué una lámina muestra un solo gráfico

El tablero existe para explorar: cinco fichas en una pantalla están bien
porque quien mira elige dónde detenerse. Una presentación existe para
**conducir**, y ahí el que elige es el que habla. Una lámina = una afirmación
= un gráfico. Lo que no entra en esa frase no entra en la lámina.

## La lámina 02 explica el índice antes de usarlo

Alberto lo pidió el 2026-12-16: "no todo el mundo sabe lo que es el gusto
global; ¿qué quiere decir gusto propio alto?". La respuesta no es una
definición en prosa sino **la cuenta dibujada**: el Top 10 de un país con el
alcance real de cada título. Con nueve barras en el 1% y una en el 97%, la
idea se entiende antes de leer la palabra "ponderado".

## Los pósters

Un título es un nombre hasta que se le ve la tapa. «Moria ×20,7» es un dato;
la tapa de Moria al lado de la de Stranger Things es un argumento. Vienen de
TMDB —`poster_path`, que el ETL ya trae en el mismo request que el resto— y
se sirven desde image.tmdb.org, no se guardan acá.

## El cierre no tiene gráfico

La última lámina son tres decisiones y una advertencia. Un gráfico ahí
competiría con lo único que uno quiere que quede: qué hacer con esto.
"""
from __future__ import annotations

import functools
import html as _html
import json
import urllib.request
from dataclasses import dataclass, field
from datetime import date

import pandas as pd
from faicons import icon_svg
from shiny import module, reactive, render, ui
from shinywidgets import output_widget, render_plotly

from src import config, charts, metrics, narrative, theme
from src.i18n import pais_label, t

TOTAL_LAMINAS = 9

# De dónde salen las tapas. El path es relativo y el ancho se elige en la URL.
TMDB_IMG = "https://image.tmdb.org/t/p/w342"

# Debajo de esto, un título se considera "no existe afuera". Es el corte que
# usa el titular de la lámina 02 para contar cuántos del Top 10 son locales.
UMBRAL_LOCAL = 0.10

# El salto de lámina se hace con teclado porque es como se pasa una
# presentación: flechas, barra espaciadora, Re/Av Pág y el clicker, que manda
# PageUp/PageDown. Escape sale, que es lo que todo el mundo intenta primero.
_JS_TECLADO = """
(function () {
  if (window.__gtiLaminas) return;
  window.__gtiLaminas = true;
  var ADELANTE = ['ArrowRight', 'PageDown', ' ', 'Spacebar'];
  var ATRAS = ['ArrowLeft', 'PageUp'];
  document.addEventListener('keydown', function (e) {
    var caja = document.getElementById('gti-laminas');
    // offsetParent nulo = la vista está oculta. Sin esto, las flechas
    // saltarían láminas mientras el usuario mira el tablero.
    if (!caja || caja.offsetParent === null) return;
    var etiqueta = (e.target.tagName || '').toLowerCase();
    if (etiqueta === 'input' || etiqueta === 'select' || etiqueta === 'textarea') return;
    var boton = null;
    if (ADELANTE.indexOf(e.key) >= 0) boton = caja.querySelector('.lam-siguiente');
    else if (ATRAS.indexOf(e.key) >= 0) boton = caja.querySelector('.lam-anterior');
    else if (e.key === 'Escape' && document.fullscreenElement) {
      document.exitFullscreen(); return;
    }
    if (boton) { e.preventDefault(); boton.click(); setTimeout(encuadrar, 60); }
  });
  // Al cambiar de lámina, acomodar la vista sola.
  //
  // Fuera de pantalla completa la lámina arranca debajo del encabezado y de
  // los filtros, y con el gráfico y el pie no entra en una ventana de 1000
  // px: medido, se pasa 235. Sin esto hay que scrollear en cada lámina, y
  // una presentación que se scrollea no se lee como una presentación.
  //
  // No se esconde nada: el tablero y los filtros siguen donde estaban. Sólo
  // se encuadra la lámina al pasar, que es lo que haría cualquiera a mano.
  function encuadrar() {
    var caja = document.getElementById('gti-laminas');
    if (!caja || caja.offsetParent === null) return;
    // En pantalla completa la caja ya ocupa todo: mover el scroll ahí no
    // tiene sentido y además pelea con el navegador.
    if (document.fullscreenElement) return;
    var arriba = caja.getBoundingClientRect().top + window.scrollY;
    // 12 px de aire para que el filete de progreso no quede pegado al borde.
    var destino = Math.max(0, arriba - 12);
    window.scrollTo({ top: destino, behavior: 'smooth' });
    // Y se comprueba que haya llegado.
    //
    // El scroll suave se anima con requestAnimationFrame, asi que no corre
    // si la pestaña esta en segundo plano —medido en produccion: con
    // 'instant' la lamina caia a 12 px y con 'smooth' el scroll se quedaba
    // en cero— y cualquier cambio de alto a mitad de camino lo cancela.
    // Si a los 700 ms no llego, se va igual, de un salto. Prefiero el salto
    // a una lamina cortada.
    setTimeout(function () {
      var caja2 = document.getElementById('gti-laminas');
      if (!caja2 || caja2.offsetParent === null) return;
      var t = caja2.getBoundingClientRect().top;
      if (t < -2 || t > 40) {
        window.scrollTo({ top: Math.max(0, caja2.getBoundingClientRect().top
                                          + window.scrollY - 12),
                          behavior: 'instant' });
      }
    }, 700);
  }
  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    if (e.target.closest('.lam-siguiente') || e.target.closest('.lam-anterior')) {
      // Shiny repinta la lámina después del clic; 60 ms alcanzan para que
      // el alto nuevo esté medido cuando se calcula adónde ir.
      setTimeout(encuadrar, 60);
    }
  });
  // Encuadrar tambien al ENTRAR a la presentacion, no solo al cambiar de
  // lamina. Se llega desde la portada del sitio, sin pasar por ningun boton
  // de la barra, asi que la primera lamina caia a 461 px del borde y su
  // parte de abajo quedaba fuera de la pantalla: justamente donde esta la
  // declaracion de alcance. Se mira si la caja paso de oculta a visible,
  // asi se encuadra una sola vez por entrada y no mientras alguien lee.
  // Encuadrar INSISTIENDO, no una vez.
  //
  // Cuatro intentos hicieron falta para entender por que fallaba en
  // produccion y no local, asi que queda escrito. Al entrar desde la
  // portada del sitio, la lamina cae a 461 px del borde. Un solo scroll no
  // alcanza porque en ese momento el documento todavia mide ~1064 px: el
  // scroll se topa en 64 y la lamina queda en 397, y cuando el documento
  // crece a 1547 ya no scrollea nadie. Medido en produccion, reproducible.
  //
  // Antes probe con dos disparos a tiempo fijo, y con un ResizeObserver
  // sobre la caja. El observador no sirve: Shiny reemplaza el nodo al
  // repintar la lamina, asi que queda mirando uno que ya no esta en la
  // pagina. Por eso cada intento vuelve a buscar el elemento por id en vez
  // de guardarselo.
  //
  // La escalera se corta sola en cuanto la lamina esta encuadrada, asi que
  // en el caso normal corre una vez.
  function encuadrarInsistiendo() {
    [150, 800, 1600, 2600, 4000].forEach(function (cuando) {
      setTimeout(function () {
        var caja = document.getElementById('gti-laminas');
        if (!caja || caja.offsetParent === null) return;
        if (document.fullscreenElement) return;
        var arriba = caja.getBoundingClientRect().top;
        if (arriba >= -2 && arriba <= 40) return;   // ya esta
        encuadrar();
      }, cuando);
    });
  }
  var visibleAntes = false;
  setInterval(function () {
    var caja = document.getElementById('gti-laminas');
    var ahora = !!(caja && caja.offsetParent !== null);
    if (ahora && !visibleAntes) encuadrarInsistiendo();
    visibleAntes = ahora;
  }, 400);
  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.lam-pantalla') : null;
    if (!b) return;
    var caja = document.getElementById('gti-laminas');
    if (!caja) return;
    if (document.fullscreenElement) document.exitFullscreen();
    else if (caja.requestFullscreen) caja.requestFullscreen();
  });
})();
"""


@dataclass
class Ficha:
    """Una tapa con su número. Lo que convierte un título en un argumento."""

    url: str | None
    titulo: str
    dato: str = ""
    etiqueta: str = ""


@dataclass
class Lamina:
    """Lo que se dibuja. `figura` None es una lámina de puro texto."""

    rotulo: str
    titular: str
    pie: str
    # Va DEBAJO del titular, no al final del pie. La lámina del índice ya
    # explicaba por qué muestra Japón cuando el filtro dice LATAM, pero lo
    # decía en la cuarta oración de un párrafo que queda abajo del gráfico:
    # Alberto lo preguntó igual, con la explicación escrita en la pantalla.
    # La información correcta en el lugar equivocado no existe.
    nota: str = ""
    figura: object | None = None
    puntos: list[str] = field(default_factory=list)
    fichas: list[Ficha] = field(default_factory=list)

    @property
    def alto(self) -> str:
        """El hueco que se le reserva al gráfico.

        Sale de la figura y no de un número escrito a mano: varios gráficos
        calculan su alto según cuántas filas tengan (`max(360, 18 * n)`), así
        que cualquier constante acá quedaría corta o dejaría un hueco en
        blanco en cuanto cambie el filtro.
        """
        if self.figura is None:
            return "0px"
        return f"{int(getattr(self.figura.layout, 'height', None) or 420) + 8}px"


@module.ui
def laminas_ui():
    return ui.div(
        ui.tags.script(_JS_TECLADO),
        ui.div(ui.output_ui("progreso"), class_="lam-progreso"),
        ui.div(
            ui.output_ui("encabezado"),
            ui.output_ui("fichas"),
            # El widget es **uno solo** y cambia de contenido. Nueve widgets,
            # uno por lámina, obligarían a calcular los nueve gráficos para
            # mostrar el primero.
            ui.div(output_widget("figura", height="100%"), class_="lam-figura"),
            ui.output_ui("cierre"),
            class_="lam-cuerpo",
        ),
        ui.output_ui("membrete"),
        ui.div(
            ui.input_action_button(
                "anterior", "", icon=icon_svg("chevron-left", height="0.9em"),
                class_="btn btn-sm lam-anterior",
            ),
            ui.div(ui.output_text("contador"), class_="lam-contador"),
            ui.input_action_button(
                "siguiente", "", icon=icon_svg("chevron-right", height="0.9em"),
                class_="btn btn-sm lam-siguiente",
            ),
            ui.div(
                ui.download_button(
                    "bajar", ui.output_text("texto_bajar", inline=True),
                    icon=icon_svg("download", height="0.75em"),
                    class_="btn btn-sm lam-bajar",
                ),
                # Con rótulo. Era un ícono solo, y nadie sabía que estaba:
                # Alberto pidió que la presentación ocupara la pantalla sin
                # enterarse de que el botón que hace exactamente eso llevaba
                # meses en esta misma barra.
                ui.input_action_button(
                    "pantalla", ui.output_text("texto_pantalla", inline=True),
                    icon=icon_svg("expand", height="0.8em"),
                    class_="btn btn-sm lam-pantalla",
                ),
                class_="lam-barra-der",
            ),
            class_="lam-barra",
        ),
        id="gti-laminas",
        class_="lam-caja",
    )


def _pct(valor, lang: str, dec: int = 0) -> str:
    """Porcentaje, con un piso: **algo distinto de cero nunca imprime 0%**.

    La curva de Argentina tuvo UN título en la semana 12 —0,23%— y la lámina
    decía "0% llegan a la 12". Es falso, y es peor que un número feo: un
    gerente de programación que se acuerda de ese título lee el 0% y concluye
    que el dato está mal. Debajo del redondeo se dice "<1%".
    """
    if valor is None:
        return "—"
    if valor > 0 and round(float(valor), dec) == 0:
        return t("menor_que", lang, valor=metrics.fmt_pct(10 ** -dec, dec, lang))
    return metrics.fmt_pct(valor, dec, lang)


def _veces(valor, lang: str) -> str:
    return f"{metrics._miles(valor, 1, lang)}×" if valor is not None else "—"


def _extremos(
    ranking: pd.DataFrame, foco: str, n: int = 7,
    elegidos: list[str] | None = None,
) -> pd.DataFrame:
    """Las dos puntas del ranking, más el mercado del usuario y su selección.

    El tablero muestra los 93 países porque ahí se explora. Una lámina con 93
    barras mide 1.700 px: no es un argumento, es un anexo. Los extremos son
    el hallazgo; el medio no dice nada que las puntas no digan mejor.

    **Pero si eligió un grupo, el grupo entra.** Elegir LATAM y no ver a
    Colombia en la lámina que ordena países es la queja de Alberto: el filtro
    parecía no hacer nada. Las puntas se quedan igual, porque son la escala
    contra la que su grupo se lee.
    """
    if len(ranking) <= 2 * n + 1:
        return ranking
    recorte = pd.concat([ranking.head(n), ranking.tail(n)])
    quiero = set(elegidos or []) | ({foco} if foco else set())
    faltan = quiero - set(recorte["pais"].astype(str))
    if faltan:
        recorte = pd.concat([recorte, ranking[ranking["pais"].astype(str).isin(faltan)]])
    recorte = recorte.drop_duplicates(subset="pais")
    # Reordenar por la posición que cada país tiene en el ranking de entrada,
    # no por una columna con nombre: el ranking ya viene ordenado y asumir
    # "indice_local" ata esta función a una sola forma de tabla.
    orden = {str(pp): i for i, pp in enumerate(ranking["pais"].astype(str))}
    return recorte.assign(
        _orden=recorte["pais"].astype(str).map(orden)
    ).sort_values("_orden").drop(columns="_orden")


@module.server
def laminas_server(
    input, output, session,
    datos,
    ranking_filtrado,
    ranking_sin_filtro,
    semanas_filtro,
    mercado,
    tk,
    lang,
    activa,
):
    indice = reactive.value(0)

    # Volver a la primera al entrar. Una presentación que se abre en la lámina
    # 5 porque alguien la dejó ahí hace tres días no es una presentación.
    @reactive.effect
    @reactive.event(activa)
    def _reiniciar():
        if activa():
            indice.set(0)

    @reactive.effect
    @reactive.event(input.siguiente)
    def _avanzar():
        indice.set(min(TOTAL_LAMINAS - 1, indice() + 1))

    @reactive.effect
    @reactive.event(input.anterior)
    def _retroceder():
        indice.set(max(0, indice() - 1))

    # ----------------------------------------------------------------- #
    # Los datos de la lámina
    # ----------------------------------------------------------------- #
    @reactive.calc
    def base() -> pd.DataFrame:
        return ranking_sin_filtro()

    @reactive.calc
    def tapas() -> dict[str, str]:
        """título → URL del póster. Vacío si el ETL corrió sin TMDB."""
        titulos = datos()[2]
        return {
            titulo: f"{TMDB_IMG}{path}"
            for titulo, path in metrics.tapas_por_titulo(titulos, lang()).items()
        }

    @reactive.calc
    def hechos() -> dict:
        ranking = ranking_filtrado()
        if ranking.empty:
            return {"vacio": True}
        return narrative.hallazgos(
            ranking, datos()[1], datos()[2], lang(), mundo=base()
        )

    @reactive.calc
    def afinidad_df() -> pd.DataFrame:
        return metrics.afinidad_por_titulo(base(), mercado())

    @reactive.calc
    def gemelos_df() -> pd.DataFrame:
        return metrics.mercados_gemelos(base(), mercado())

    @reactive.calc
    def curva_df() -> pd.DataFrame:
        """La curva del mercado elegido, no la del mundo.

        Dos mesas del Round 6 encontraron, por separado, que ésta era la
        única lámina de un deck armado alrededor de "mi mercado" que
        ignoraba el selector. Y al filtrarla aparece un hallazgo que la
        global tapaba: Argentina retiene 65% a la semana 2 contra 61% del
        país medio.
        """
        propio = base()[base()["pais"] == mercado()]
        return metrics.curva_de_vida(propio if not propio.empty else base())

    @reactive.calc
    def curva_global_df() -> pd.DataFrame:
        """El país medio del mundo, no el de la selección."""
        return metrics.curva_de_vida(base())

    @reactive.calc
    def seleccion() -> list[str]:
        """Los países que el usuario eligió con el filtro de Mercados.

        El índice se **calcula** contra el mundo —así está definido, y
        medirlo contra cinco países daría otro número con el mismo nombre—,
        pero las láminas tienen que **mostrar** lo que él eligió. Hasta ahora
        no: elegía LATAM y las cuatro primeras láminas seguían contando el
        mundo entero, que es lo que lo hizo preguntar por qué veía Japón
        comparando mercados de LATAM.

        Vacío significa "todos": no hay recorte que aplicar.
        """
        todo = base()
        filtrado = ranking_filtrado()
        if filtrado.empty or todo.empty:
            return []
        elegidos = set(filtrado["pais"].astype(str))
        if elegidos >= set(todo["pais"].astype(str)):
            return []
        return sorted(elegidos)

    @reactive.calc
    def gusto_df() -> pd.DataFrame:
        """El ranking de gusto propio: lo usan la lámina 02 y la 03.

        Una sola vez y compartido, para que las dos láminas no puedan estar
        mirando rankings distintos.
        """
        return metrics.ranking_paises_por_gusto(base())

    @reactive.calc
    def pais_mas_propio() -> str:
        """El país que protagoniza la lámina explicativa.

        El de gusto más propio y no el mercado del usuario: la lámina enseña
        el concepto, y se enseña con el caso extremo. Con Argentina en 0,46
        el gráfico no muestra nada obvio; con Japón en 0,92, sí.
        """
        ranking = gusto_df()
        if ranking.empty:
            return mercado()
        return str(ranking.iloc[0]["pais"])

    @reactive.calc
    def desglose_df() -> pd.DataFrame:
        return metrics.desglose_del_indice(base(), pais_mas_propio())

    @reactive.calc
    def barridos_df() -> pd.DataFrame:
        """Los barridos salen del histórico entero, no de la ventana.

        El resto de la presentación respeta el filtro de período, y está
        bien: son cifras de «ahora». Ésta no. Son cuatro semanas en cinco
        años y medio, y con el filtro por defecto de 52 semanas ninguna de
        ellas entraría: la lámina diría que nunca pasó.
        """
        return metrics.dominio_semanal(datos()[0])

    def _todo():
        """Los argumentos de `_construir`, en un solo lugar.

        La pantalla y el descargable tienen que armar las MISMAS láminas: si
        el export recalculara por su cuenta, el archivo que Alberto manda por
        mail diría cosas distintas a las que acaba de mostrar.
        """
        return dict(
            lg=lang(), paleta=tk(), h=hechos(), base=base(), foco=mercado(),
            sem=semanas_filtro(), af=afinidad_df(), gem=gemelos_df(),
            curva=curva_df(), curva_global=curva_global_df(),
            desglose=desglose_df(), gusto=gusto_df(),
            pais_expl=pais_mas_propio(), tapas=tapas(),
            seleccion=seleccion(),
            barridos=barridos_df(),
        )

    @reactive.calc
    def lamina() -> Lamina:
        return _construir(indice(), **_todo())

    # ----------------------------------------------------------------- #
    # Lo que se dibuja
    # ----------------------------------------------------------------- #
    @render.ui
    def encabezado():
        lam = lamina()
        partes = [
            ui.div(lam.rotulo, class_="lam-rotulo"),
            ui.div(lam.titular, class_="lam-titular"),
        ]
        if lam.nota:
            partes.append(ui.div(ui.HTML(lam.nota), class_="lam-nota"))
        return ui.div(*partes, class_="lam-texto")

    @render.ui
    def fichas():
        lam = lamina()
        if not lam.fichas:
            return None
        return ui.div(*[_ficha_ui(f) for f in lam.fichas], class_="lam-fichas")

    @render.ui
    def cierre():
        lam = lamina()
        bloques = []
        if lam.puntos:
            bloques.append(
                ui.tags.ol(
                    *[ui.tags.li(ui.HTML(p)) for p in lam.puntos],
                    class_="lam-puntos",
                )
            )
        if lam.pie:
            bloques.append(ui.div(ui.HTML(lam.pie), class_="lam-pie"))
        # La altura del hueco del gráfico se fija acá y no en el UI estático
        # porque cambia por lámina: el ranking de 93 países necesita más alto
        # que la curva de vida, y una altura única deja la mitad en blanco.
        bloques.append(
            ui.tags.style(f"#gti-laminas .lam-figura {{ height: {lam.alto}; }}")
        )
        return ui.div(*bloques, class_="lam-abajo")

    @render_plotly
    def figura():
        lam = lamina()
        if lam.figura is None:
            # Una figura vacía y transparente: devolver None rompe el widget.
            return charts.vacio(tk(), lang(), 10)
        return lam.figura

    @render.ui
    def membrete():
        """El pie membretado, en TODAS las láminas.

        Una presentación que se comparte sale de su contexto: la lámina 4 se
        saca por pantalla, se pega en un mail, se proyecta sola. Si la firma y
        el aviso de borrador están sólo en la portada, esa lámina viaja sin
        decir de quién es ni qué es.
        """
        lg = lang()
        sem = semanas_filtro()
        periodo = (
            f"{min(sem).strftime('%m/%Y')} – {max(sem).strftime('%m/%Y')}"
            if sem else "—"
        )
        return ui.div(
            ui.span(t("sello_borrador", lg), class_="sello-chapa"),
            ui.span(theme.AUTOR, class_="lam-firma"),
            ui.span(f"{t('fuente', lg)}: Netflix Top 10 · TMDB", class_="lam-fuente"),
            ui.span(periodo, class_="lam-periodo"),
            class_="lam-membrete",
        )

    @render.ui
    def progreso():
        actual = indice()
        return ui.div(
            *[
                ui.span(class_=f"lam-punto{' es-actual' if i == actual else ''}")
                for i in range(TOTAL_LAMINAS)
            ],
            class_="lam-puntos-fila",
        )

    @render.text
    def contador():
        return f"{indice() + 1} / {TOTAL_LAMINAS}"

    @render.text
    def texto_bajar():
        return t("descargar_presentacion", lang())

    @render.text
    def texto_pantalla():
        return t("pantalla_completa", lang())

    @render.download(
        filename=lambda: (
            f"Indice de Gusto Global - {date.today():%Y%m%d} - {theme.AUTOR}.html"
        )
    )
    def bajar():
        contexto = _todo()
        laminas = [_construir(i, **contexto) for i in range(TOTAL_LAMINAS)]
        yield _exportar_html(
            laminas, contexto["lg"], contexto["paleta"], contexto["sem"]
        )


def _ficha_ui(f: Ficha):
    tapa = (
        ui.img(src=f.url, alt=f.titulo, class_="lam-tapa", loading="lazy")
        if f.url
        # Sin tapa, un rectángulo con el nombre. Un hueco vacío donde debería
        # haber una imagen se lee como un error de carga.
        else ui.div(f.titulo[:28], class_="lam-tapa lam-tapa-vacia")
    )
    return ui.div(
        tapa,
        ui.div(
            ui.div(f.dato, class_="lam-ficha-dato"),
            ui.div(f.titulo, class_="lam-ficha-titulo"),
            ui.div(f.etiqueta, class_="lam-ficha-etiqueta"),
            class_="lam-ficha-texto",
        ),
        class_="lam-ficha",
    )


# ---------------------------------------------------------------------- #
# El contenido de cada lámina
#
# Función libre y no un método del servidor: la usan el render reactivo y la
# exportación. Un solo lugar donde se decide qué dice cada lámina.
# ---------------------------------------------------------------------- #
def _puesto_en_el_ranking(gusto: pd.DataFrame, pais: str):
    """(puesto, total) del mercado dentro del ranking global del índice.

    El puesto es lo que contesta la pregunta que el número solo no
    contesta: 0,45 no significa nada hasta saber que es el 58 de 93.
    """
    if gusto.empty or "indice_local" not in gusto.columns:
        return None, 0
    orden = gusto.dropna(subset=["indice_local"]).sort_values(
        "indice_local", ascending=False
    )
    nombres = [str(p) for p in orden["pais"]]
    if pais not in nombres:
        return None, len(nombres)
    return nombres.index(pais) + 1, len(nombres)


def _extremos_nombrables(
    gusto: pd.DataFrame, seleccion, lang: str, excluir: str = ""
) -> tuple[dict, dict, bool]:
    """Los dos países que la lámina del índice va a nombrar.

    Siempre con el índice global —el único que el enjambre dibuja— pero
    eligiendo entre los países que el usuario filtró, si filtró alguno.
    Nombrar a Japón cuando se está mirando LATAM no le sirve a nadie; decir
    que Brasil está en 0,234 cuando su punto está en 0,473, menos.
    """
    if gusto.empty or "indice_local" not in gusto.columns:
        return {}, {}, False
    elegidos = [str(p) for p in (seleccion or [])]
    recorte = gusto[gusto["pais"].astype(str).isin(elegidos)] if elegidos else gusto
    # El mercado de la persona se nombra aparte, primero y con su puesto.
    # Si además saliera como extremo, la frase lo diría dos veces.
    if excluir:
        recorte = recorte[recorte["pais"].astype(str) != str(excluir)]
    # Si lo filtrado no deja a nadie con datos suficientes —o deja uno
    # solo—, se nombran los extremos del mundo antes que no decir nada,
    # pero la frase tiene que avisar que ya no está hablando del filtro.
    #
    # Sin nada filtrado, el recorte es el mundo entero: ahí tampoco se puede
    # decir "de los mercados que elegiste", porque no eligió ninguno.
    del_filtro = bool(elegidos) and len(recorte) >= 2
    if elegidos and not del_filtro:
        recorte = gusto
        if excluir:
            recorte = recorte[recorte["pais"].astype(str) != str(excluir)]
    if len(recorte) < 2:
        return {}, {}, False
    recorte = recorte.sort_values("indice_local", ascending=False)
    def ficha(fila):
        return {"pais": pais_label(str(fila["pais"]), lang),
                "crudo": str(fila["pais"]),
                "indice": round(float(fila["indice_local"]), 4)}
    return ficha(recorte.iloc[0]), ficha(recorte.iloc[-1]), del_filtro


def _indice_panel(gusto: pd.DataFrame, pais: str) -> float | None:
    """El índice agregado de un país, el que muestra el resto del deck."""
    if gusto.empty or "indice_local" not in gusto.columns:
        return None
    fila = gusto[gusto["pais"] == pais]
    return float(fila["indice_local"].iloc[0]) if len(fila) else None


def _numerar(i: int, texto: str) -> str:
    """El número del rótulo sale del índice, no del texto.

    Estaba escrito a mano en cada string de i18n ("02 · Pero cada país…") y
    al insertar la lámina explicativa quedaron DOS láminas "02", en los dos
    idiomas. Un número que se escribe a mano se desfasa la primera vez que
    alguien reordena. La portada y el cierre no se numeran.
    """
    if i == 0 or i == TOTAL_LAMINAS - 1:
        return texto
    return f"{i:02d} · {texto}"


def _construir(
    i, lg, paleta, h, base, foco, sem, af, gem, curva, curva_global, desglose,
    gusto, pais_expl, tapas, seleccion, barridos,
) -> Lamina:
    pais = pais_label(foco, lg)

    if h.get("vacio"):
        return Lamina(
            rotulo=t("lam_sin_datos_rotulo", lg),
            titular=t("lam_sin_datos", lg),
            pie="",
        )

    if i == 0:
        periodo = (
            f"{min(sem).strftime('%m/%Y')} – {max(sem).strftime('%m/%Y')}"
            if sem else "—"
        )
        lider = h.get("lider") or {}
        # Una pared de tapas. El directorio y el director de arte
        # coincidieron sin haberse oído: era la única lámina sin un solo
        # dato, y la primera que se ve.
        ultima = base[base["semana"] == base["semana"].max()]
        total_paises = int(ultima["pais"].nunique())
        top = (
            ultima.groupby("titulo", observed=True)["pais"].nunique()
            .sort_values(ascending=False).head(6)
        )
        # Las tapas llevaban título y nada más. Alberto: "veo los títulos con
        # las carátulas, eso me parece que está bien, pero no lo entiendo muy
        # bien" — no decían qué eran ni por qué estaban en ese orden, así que
        # eran seis imágenes sin argumento. Ahora cada una trae su cifra, que
        # es además la que las ordena.
        portada = [
            Ficha(
                tapas.get(str(tt)),
                str(tt),
                metrics.fmt_entero(int(n), lg),
                t("ficha_paises_top", lg),
            )
            for tt, n in top.items() if tapas.get(str(tt))
        ]
        return Lamina(
            rotulo=t("app_subtitulo", lg),
            titular=t("app_titulo", lg),
            fichas=portada,
            puntos=[t("lam_0_que_son", lg,
                      total=metrics.fmt_entero(total_paises, lg))],
            # Las tres preguntas del primer round fueron la misma: de qué
            # está hecho este dato. "¿93 es Netflix entero?" (no: publica 93
            # de más de 190). "El Top 10 es un orden, no un volumen, y vos
            # sumás el #1 de Uruguay con el de Brasil" (sí, y a propósito).
            # Ninguna estaba contestada en ninguna lámina, así que el que
            # preguntaba se quedaba sin saber si yo lo sabía. Va en la
            # portada, que es donde se declara el alcance de lo que sigue.
            nota=t("lam_0_alcance", lg,
                   total=metrics.fmt_entero(total_paises, lg)),
            pie=t(
                "lam_0_pie", lg,
                periodo=periodo,
                paises=metrics.fmt_entero(h.get("paises"), lg),
                semanas=metrics.fmt_entero(h.get("semanas"), lg),
                # Sin líder no se escribe la frase: el pie se arma aparte,
                # abajo, en vez de poner una raya donde va el título.
                titulo=lider.get("titulo") or "",
                pct=_pct((lider.get("alcance") or 0) * 100, lg),
            ),
        )

    if i == 1:
        # El titular sale del MISMO frame que dibuja la barra. Antes venía de
        # `hallazgos` —presencia en el Top 10, 90 países— mientras el gráfico
        # contaba primeros puestos, 64. Dos cifras ciertas, una al lado de la
        # otra, que se leían como un error.
        ultima = base[base["semana"] == base["semana"].max()]
        primeros = ultima[ultima["puesto"] == 1]
        # El gráfico contaba el mundo aunque el usuario hubiera elegido
        # LATAM. "No se entiende que son 93 países en el gráfico y estoy
        # seleccionando Argentina LATAM": tenía razón dos veces — ni decía
        # cuántos países eran, ni respetaba su elección.
        if seleccion:
            recorte = primeros[primeros["pais"].astype(str).isin(seleccion)]
            if not recorte.empty:
                primeros = recorte
        # Hay dos #1 por país, uno por lista. Se elige el más extendido de las
        # dos y desde ahí la lámina habla sólo de su lista: la frase dice si
        # es película o serie, y el total es el de los países con esa lista.
        conteo = (
            primeros.groupby(["categoria", "titulo"], observed=True)["pais"]
            .nunique().sort_values(ascending=False)
        )
        if not len(conteo):
            return Lamina(_numerar(i, t("lam_1_rotulo", lg)), t("lam_sin_datos", lg), "")
        lista, lider_tt = (str(x) for x in conteo.index[0])
        primeros = primeros[primeros["categoria"] == lista]
        return Lamina(
            rotulo=_numerar(i, t("lam_1_rotulo", lg)),
            # El total tiene que salir del MISMO frame que el numerador.
            # Con el recorte por selección decía "1 de los 93 países": la
            # cuenta de arriba filtrada y la de abajo del mundo entero.
            titular=t("lam_1_titular_films" if lista == "Films"
                      else "lam_1_titular_tv", lg, titulo=lider_tt,
                      paises=int(conteo.iloc[0]),
                      total=int(primeros["pais"].nunique())),
            pie=(
                (t("lam_1_pie", lg,
                   distintos=h.get("lideres_distintos"),
                   de_uno=h.get("lideres_de_un_pais"),
                   no_viajan=h.get("lideres_que_no_viajan", 0))
                 if h.get("lideres_distintos") and h.get("lideres_de_un_pais")
                 else "")
                + t("lam_1_alcance", lg,
                    n=metrics.fmt_entero(int(primeros["pais"].nunique()), lg),
                    ambito=(t("ambito_seleccion", lg) if seleccion
                            else t("ambito_mundo", lg)))
            ),
            # Catorce barras iguales para un titular que habla de UN
            # título. El planisferio dice hasta dónde llegó sin leer un número.
            figura=charts.mapa_de_lideres(
                sorted(primeros[primeros["titulo"] == lider_tt]["pais"]
                       .astype(str).unique()),
                sorted(primeros["pais"].astype(str).unique()),
                paleta, lg, alto=400,
                color=theme.color_categoria(lista, paleta),
            ),
            fichas=[Ficha(tapas.get(lider_tt), lider_tt,
                          f"#1 × {int(conteo.iloc[0])}", t("eje_paises", lg))],
        )

    if i == 2:
        # La lámina que explica el índice ANTES de usarlo.
        pais_e = pais_label(pais_expl, lg)
        if desglose.empty:
            return Lamina(_numerar(i, t("lam_expl_rotulo", lg)), t("lam_sin_datos", lg), "")
        locales = int((desglose["alcance"] < UMBRAL_LOCAL).sum())
        prom = float(desglose["aporte"].sum() / desglose["peso"].sum())
        return Lamina(
            rotulo=_numerar(i, t("lam_expl_rotulo", lg)),
            titular=t("lam_expl_titular", lg, n=locales, pais=pais_e),
            # Un decimal, no cero. Con "100% - 8% = 0,916" la resta no cierra
            # a la vista y toda la lámina pierde autoridad: lo primero que
            # hace un gerente con una cuenta en pantalla es rehacerla.
            # **El número de esta lámina NO es el de la siguiente**, y eso
            # hay que decirlo acá o el deck se contradice solo: 0,916 (una
            # semana, películas) contra 0,866 (52 semanas, ambas categorías),
            # las dos llamadas "el índice", a una tecla de distancia. Es el
            # mismo error que ya había pasado en la lámina 01 con 90 contra
            # 64, y vuelve a aparecer cada vez que una lámina calcula sobre
            # un recorte distinto del resto.
            pie=(
                t("lam_expl_pie", lg,
                  prom=_pct(prom * 100, lg, 1),
                  indice=metrics._miles(1 - prom, 3, lg))
                + t("lam_expl_alcance", lg,
                    semanas=metrics.fmt_entero(len(sem), lg), pais=pais_e,
                    panel=metrics._miles(_indice_panel(gusto, pais_expl), 3, lg))
                # "¿Por qué me aparecen tantos de Japón si estoy comparando
                # mercados de LATAM?" Porque el concepto se enseña con el
                # caso extremo — pero la lámina nunca lo decía, así que
                # parecía que el filtro no funcionaba. Ahora lo dice, y de
                # paso da el número del mercado propio para comparar.
            ),
            # Subida del pie al encabezado: es la primera pregunta que hace
            # cualquiera que esté mirando LATAM y vea Japón en pantalla.
            nota=(
                t("lam_expl_por_que", lg, pais=pais_e, mercado=pais,
                  suyo=metrics._miles(_indice_panel(gusto, foco), 3, lg))
                if pais_expl != foco else ""
            ),
            figura=charts.explicacion_indice(
                desglose, paleta, lg, pais_e,
                total_paises=int(
                    base[base["semana"] == base["semana"].max()]["pais"].nunique()
                ),
            ),
        )

    if i == 3:
        # Los dos extremos salen del MISMO ranking que dibuja el enjambre.
        #
        # Antes venían de `hallazgos`, que los calcula sobre el ranking
        # filtrado. Con "LATAM" elegido eran 7 países, y el índice pasa a
        # medir otra cosa —"no aparece en ningún otro país de LATAM" en vez
        # de "del mundo"— así que daba números mucho más chicos. El titular
        # decía que Brasil estaba en 0,234 mientras su punto, dibujado desde
        # el ranking de los 93, caía en 0,473. La frase y el gráfico de la
        # misma lámina afirmaban dos cosas distintas.
        #
        # El índice es global por definición. El filtro de países elige a
        # quién se nombra, no contra quién se compara.
        #
        # **Y el protagonista es el mercado de quien mira, no el extremo.**
        # Con "Mi mercado: Argentina" y "Mercados: LATAM" en pantalla, el
        # titular hablaba de Uruguay y de Chile. Alberto, el 2026-12-18:
        # "sigo sin entender cómo es que estoy seleccionando Argentina,
        # Latinoamérica, y me está hablando de Uruguay. Me parece
        # incoherente". Lo es: la lámina contestaba una pregunta que nadie
        # había hecho. Ahora abre con Argentina y su puesto —que es lo que
        # vuelve legible al 0,45— y recién después nombra los extremos de
        # lo que eligió, para dar la escala.
        alto, bajo, del_filtro = _extremos_nombrables(
            gusto, seleccion, lg, excluir=foco
        )
        mio = _indice_panel(gusto, foco)
        puesto, total_mercados = _puesto_en_el_ranking(gusto, foco)
        # Sin esto la lámina imprime "— ve cosas que casi nadie ve: su índice
        # es — sobre 1" en cuerpo 30, proyectado. Pasa de verdad: con el
        # período en "Último mes" son 4 semanas, y ningún país llega al
        # mínimo de 12 que pide el ranking, así que `gusto` viene vacío.
        # Una lámina no puede quedar con rayas donde van los datos; si no
        # hay con qué comparar, lo que corresponde es decir por qué.
        if not alto or not bajo:
            return Lamina(
                rotulo=_numerar(i, t("lam_2_rotulo", lg)),
                titular=t("lam_2_corto", lg, minimo=config.SENAL_MIN_SEMANAS_PAIS),
                pie=t("lam_2_corto_pie", lg, minimo=config.SENAL_MIN_SEMANAS_PAIS),
            )
        if mio is not None and puesto:
            return Lamina(
                rotulo=_numerar(i, t("lam_2_rotulo", lg)),
                titular=t(
                    "lam_2_titular_mi", lg,
                    mercado=pais,
                    i_mio=metrics._miles(mio, 2, lg),
                    puesto=metrics.fmt_entero(puesto, lg),
                    total=metrics.fmt_entero(total_mercados, lg),
                    de_donde=t("lam_2_entre_elegidos" if del_filtro
                               else "lam_2_entre_todos", lg),
                    alto=alto["pais"],
                    i_alto=metrics._miles(alto.get("indice"), 2, lg),
                    bajo=bajo["pais"],
                    i_bajo=metrics._miles(bajo.get("indice"), 2, lg),
                ),
                # Qué quiere decir alto y bajo, y —la pregunta de Alberto—
                # contra quién se compara, pegado al titular y no enterrado
                # cuatro oraciones abajo.
                nota=t("lam_2_contra_quien", lg,
                       total=metrics.fmt_entero(total_mercados, lg)),
                pie=t("lam_2_pie", lg),
                figura=charts.enjambre_de_gusto(
                    gusto, paleta, lg,
                    nombrados=[foco, alto["crudo"], bajo["crudo"]],
                    foco=foco,
                ),
            )
        return Lamina(
            rotulo=_numerar(i, t("lam_2_rotulo", lg)),
            titular=t(
                "lam_2_titular", lg,
                alto=alto["pais"], g_alto=t("gloss_alto", lg),
                # Dos decimales, no tres. "0,866" parece una medición;
                # es un promedio sobre 52 semanas por 10 puestos, y la
                # tercera cifra no sostiene esa promesa. Sirve para
                # ORDENAR a los 93 países, que es lo que hace el enjambre,
                # no para leerla. El gráfico conserva la precisión; el
                # titular, que es el que se cita, no la promete.
                i_alto=metrics._miles(alto.get("indice"), 2, lg),
                bajo=bajo["pais"], g_bajo=t("gloss_bajo", lg),
                i_bajo=metrics._miles(bajo.get("indice"), 2, lg),
            ),
            pie=t("lam_2_pie", lg),
            # Mostraba 24 de 93 países mientras el titular nombraba a los
            # dos extremos, y pintaba de acento a un tercero. Ahora están
            # los noventa y tres, y los nombrados son los de la frase.
            figura=charts.enjambre_de_gusto(
                gusto, paleta, lg,
                nombrados=[alto["crudo"], bajo["crudo"]],
            ),
        )

    if i == 4:
        arriba = af.iloc[0] if len(af) else None
        abajo = af.iloc[-1] if len(af) else None
        if arriba is None:
            return Lamina(_numerar(i, t("lam_3_rotulo", lg, pais=pais)), t("lam_sin_datos", lg), "")
        t_arr, t_aba = str(arriba["titulo"]), str(abajo["titulo"])
        # La lámina contrasta "lo que rinde acá" con "lo que no". Con una
        # ventana corta puede quedar un solo título con datos suficientes, y
        # entonces decía «"The Body" hizo 1,4× ... "The Body", 1,4×»:
        # el título contra sí mismo, con las dos tapas iguales al lado. Un
        # contraste necesita dos cosas distintas.
        if t_arr == t_aba:
            return Lamina(
                rotulo=_numerar(i, t("lam_3_rotulo", lg, pais=pais)),
                titular=t("lam_3_uno_solo", lg, titulo=t_arr, pais=pais,
                          x=_veces(float(arriba["afinidad"]), lg)),
                pie=t("lam_3_uno_solo_pie", lg),
                figura=charts.afinidad_divergente(af, paleta, lg),
            )
        return Lamina(
            rotulo=_numerar(i, t("lam_3_rotulo", lg, pais=pais)),
            titular=t("lam_3_titular", lg, arriba=t_arr,
                      x_arriba=_veces(float(arriba["afinidad"]), lg),
                      abajo=t_aba,
                      x_abajo=_veces(float(abajo["afinidad"]), lg), pais=pais),
            pie=t("lam_3_pie", lg) + t("lam_3_formula", lg),
            figura=charts.afinidad_divergente(af, paleta, lg),
            # Las dos tapas, una al lado de la otra: es lo que convierte
            # "×20,7 contra ×0,7" en algo que se discute en una reunión.
            fichas=[
                Ficha(tapas.get(t_arr), t_arr,
                      _veces(float(arriba["afinidad"]), lg), t("ficha_rinde", lg)),
                Ficha(tapas.get(t_aba), t_aba,
                      _veces(float(abajo["afinidad"]), lg), t("ficha_no_rinde", lg)),
            ],
        )

    if i == 5:
        cerca = gem.iloc[0] if len(gem) else None
        lejos = gem.iloc[-1] if len(gem) else None
        return Lamina(
            rotulo=_numerar(i, t("lam_4_rotulo", lg)),
            titular=(
                t("lam_4_titular", lg, pais=pais,
                  gemelo=pais_label(str(cerca["pais"]), lg),
                  pct_alto=_pct(float(cerca["solapamiento"]), lg),
                  lejano=pais_label(str(lejos["pais"]), lg),
                  pct_bajo=_pct(float(lejos["solapamiento"]), lg))
                if cerca is not None else t("lam_sin_datos", lg)
            ),
            pie=t("lam_4_pie", lg),
            # "84% de parecido. ¿84% de qué? ¿Y es mucho? Si todos los pares
            # de LATAM dan 80-85, tu titular no dice nada." La función ya
            # devolvía los 92 pares; la lámina mostraba sólo los extremos y
            # se quedaba sin la escala que los hace legibles.
            nota=(
                t("lam_4_referencia", lg, pais=pais,
                  cuantos=metrics.fmt_entero(len(gem), lg),
                  mediana=_pct(float(gem["solapamiento"].median()), lg),
                  alto=_pct(float(cerca["solapamiento"]), lg))
                if cerca is not None else ""
            ),
            figura=charts.mercados_gemelos(gem, paleta, lg),
        )

    if i == 6:
        s2 = float(curva.iloc[1]["supervivencia"]) if len(curva) > 1 else None
        fin = curva.iloc[-1] if len(curva) else None
        g_s2 = (
            float(curva_global.iloc[1]["supervivencia"])
            if len(curva_global) > 1 else None
        )
        return Lamina(
            rotulo=_numerar(i, t("lam_5_rotulo", lg)),
            titular=(
                # "Solo el <1%" no es una frase.
                t("lam_5_titular_minimo"
                  if 0 < float(fin["supervivencia"]) < 1 else "lam_5_titular",
                  lg, pais=pais, s2=_pct(s2, lg),
                  s_fin=_pct(float(fin["supervivencia"]), lg),
                  n_fin=int(fin["semana_de_vida"]))
                if fin is not None else t("lam_sin_datos", lg)
            ),
            pie=t("lam_5_pie", lg, pais=pais, global_s2=_pct(g_s2, lg)),
            figura=charts.curva_de_vida(curva, paleta, lg),
        )

    if i == 7:
        plenos = barridos[barridos["share"] >= 1.0] if len(barridos) else barridos
        if not len(barridos):
            return Lamina(_numerar(i, t("lam_barr_rotulo", lg)),
                          t("lam_sin_datos", lg), "")
        titulos_plenos = list(dict.fromkeys(plenos["titulo"].astype(str)))
        # Lo que estuvo más cerca sin lograrlo. Es la mitad de la historia:
        # sin eso, «cuatro veces» no tiene con qué compararse.
        casi = barridos[barridos["share"] < 1.0].nlargest(1, "share")
        fila = casi.iloc[0] if len(casi) else None
        return Lamina(
            rotulo=_numerar(i, t("lam_barr_rotulo", lg)),
            titular=(
                t("lam_barr_titular", lg,
                  veces=metrics.fmt_entero(len(plenos), lg),
                  semanas=metrics.fmt_entero(len(barridos), lg),
                  titulos=" · ".join(titulos_plenos))
                if len(plenos) else t("lam_barr_ninguno", lg,
                                      semanas=metrics.fmt_entero(len(barridos), lg))
            ),
            pie=(
                t("lam_barr_pie", lg,
                  titulo=str(fila["titulo"]),
                  falta=metrics.fmt_entero(int(fila["de"]) - int(fila["paises"]), lg),
                  de=metrics.fmt_entero(int(fila["de"]), lg),
                  fecha=str(pd.Timestamp(fila["semana"]).date()))
                if fila is not None else ""
            ),
            figura=charts.barridos(barridos, paleta, lg),
            fichas=[
                Ficha(tapas.get(x), x,
                      metrics.fmt_entero(
                          int(plenos[plenos["titulo"] == x]["de"].iloc[0]), lg),
                      t("ficha_barrido", lg))
                for x in titulos_plenos[:2]
            ],
        )

    # Cierre. Sin gráfico: las tres decisiones son lo único que tiene que
    # quedar, y un gráfico acá competiría con ellas.
    g = h.get("gusto") or {}
    alto = (g.get("mas_propio") or {}).get("pais")
    cerca = pais_label(str(gem.iloc[0]["pais"]), lg) if len(gem) else None
    titulo_af = str(af.iloc[0]["titulo"]) if len(af) else None
    s2 = _pct(float(curva.iloc[1]["supervivencia"]), lg) if len(curva) > 1 else None
    return Lamina(
        rotulo=t("lam_6_rotulo", lg),
        titular=t("lam_6_titular", lg),
        # Cada decisión sale sólo si tiene su dato. Antes se imprimían con
        # una raya en el medio —"lo que funciona en — se compra para
        # Argentina"— y ésta es la lámina que queda proyectada al final,
        # con las tres cosas que la gente se lleva. Una decisión sin su
        # número no es una decisión; es mejor que no esté.
        puntos=[p for p in (
            # Cuando el mercado elegido ES el de gusto más propio, la frase
            # larga decía "Japón ... en Japón". Es la misma decisión; sólo
            # cambia cómo se dice.
            (t("lam_6_p1_mismo" if alto == pais else "lam_6_p1", lg,
               pais=alto, titulo=titulo_af, mercado=pais)
             if alto and titulo_af else None),
            (t("lam_6_p2", lg, pais=pais, gemelo=cerca) if cerca else None),
            (t("lam_6_p3", lg, s2=s2) if s2 else None),
        ) if p] or [t("lam_6_sin_datos", lg)],
        pie=(
            t("lam_6_pie", lg, cobertura=_pct(h.get("cobertura"), lg, 1))
            + " " + t("lam_6_limite", lg)
        ),
    )


# ---------------------------------------------------------------------- #
# La exportación
# ---------------------------------------------------------------------- #
# Las formas de los países no vienen dentro de plotly.js: las pide a esta
# dirección, la misma que usa el navegador cuando se mira la app.
GEOMETRIA_URL = "https://cdn.plot.ly/un/world_110m.json"


@functools.lru_cache(maxsize=1)
def _bajar_geometria() -> str:
    with urllib.request.urlopen(GEOMETRIA_URL, timeout=6) as r:
        crudo = r.read().decode("utf-8")
    if "objects" not in json.loads(crudo):
        raise ValueError("no es un topojson")
    return crudo.replace("</", "<\\/")


def _geometria_embebida() -> str:
    """El mapamundi adentro del archivo, para que se vea sin internet.

    Si no se puede bajar, el archivo sale igual: el navegador la pide solo al
    abrirlo, y lo único que se pierde es verla sin conexión. Un fallo no queda
    en la memoria de `lru_cache`: la próxima descarga lo vuelve a intentar.
    """
    try:
        return ("<script>window.PlotlyGeoAssets={topojson:{world_110m:"
                f"{_bajar_geometria()}}}}};</script>")
    except (OSError, ValueError):
        return ""


def _exportar_html(laminas, lg, paleta, sem) -> str:
    """Un archivo solo, que se abre con doble clic y se imprime a PDF.

    No hay PowerPoint ni LibreOffice en esta máquina, y kaleido —lo que
    convertiría los gráficos en PNG— tampoco está. Un HTML autocontenido es
    lo que de verdad se puede generar acá, y además es mejor: los gráficos
    siguen teniendo tooltips.

    **plotly.js va embebido, no por CDN.** El archivo pesa unos 4 MB, pero se
    abre en un avión. Un deck que necesita internet para dibujar sus propios
    gráficos no es un deck que uno manda por mail.
    """
    def esc(x):
        return _html.escape(str(x))

    periodo = (
        f"{min(sem).strftime('%m/%Y')} – {max(sem).strftime('%m/%Y')}"
        if sem else "—"
    )
    pie_fijo = (
        f'<div class="pie"><span class="chapa">{esc(t("sello_borrador", lg))}</span>'
        f'<span class="firma">{esc(theme.AUTOR)}</span>'
        f'<span class="fuente">{esc(t("fuente", lg))}: Netflix Top 10 · TMDB</span>'
        f'<span class="periodo">{esc(periodo)}</span></div>'
    )

    cuerpo, primera_figura = [], True
    for n, lam in enumerate(laminas, start=1):
        partes = [
            f'<div class="rotulo">{esc(lam.rotulo)}</div>',
            f"<h2>{esc(lam.titular)}</h2>",
            (f'<div class="nota nota-arriba">{lam.nota}</div>' if lam.nota else ""),
        ]
        if lam.fichas:
            tarjetas = []
            for f in lam.fichas:
                img = (
                    f'<img src="{esc(f.url)}" alt="{esc(f.titulo)}">'
                    if f.url else f'<div class="sin-tapa">{esc(f.titulo[:28])}</div>'
                )
                tarjetas.append(
                    f'<div class="ficha">{img}<div><div class="dato">{esc(f.dato)}'
                    f'</div><div class="tt">{esc(f.titulo)}</div>'
                    f'<div class="et">{esc(f.etiqueta)}</div></div></div>'
                )
            partes.append(f'<div class="fichas">{"".join(tarjetas)}</div>')
        if lam.figura is not None:
            partes.append(lam.figura.to_html(
                include_plotlyjs=True if primera_figura else False,
                full_html=False, config={"displayModeBar": False},
            ))
            primera_figura = False
        if lam.puntos:
            items = "".join(f"<li>{p}</li>" for p in lam.puntos)
            partes.append(f'<ol class="puntos">{items}</ol>')
        if lam.pie:
            partes.append(f'<div class="nota">{lam.pie}</div>')
        partes.append(pie_fijo)
        partes.append(f'<div class="folio">{n} / {len(laminas)}</div>')
        cuerpo.append(f'<section class="lamina">{"".join(partes)}</section>')

    # Las MEDIDAS salen de `theme.LAMINA`, el mismo diccionario que alimenta
    # las variables CSS de la app. Los selectores no se pueden compartir —son
    # dos DOM distintos, uno con Bootstrap y otro no— pero los números sí, y
    # son los que hacen que la pieza se vea igual salga de donde salga.
    L = theme.LAMINA
    estilo = f"""
      :root {{ --ink:{paleta['ink']}; --ink2:{paleta['ink2']};
               --muted:{paleta['muted']}; --rojo:{paleta['rojo']};
               --acento:{paleta['acento']}; --borde:{paleta['borde']}; }}
      * {{ box-sizing: border-box; }}
      body {{ margin:0; background:#e9e9e6; color:var(--ink);
              font-family:{theme.FUENTE}; }}
      .lamina {{ background:{paleta['surface']}; max-width:1100px;
                 margin:22px auto; padding:38px 46px 26px;
                 border-top:4px solid var(--rojo);
                 box-shadow:0 1px 4px rgba(0,0,0,.10); position:relative; }}
      .rotulo {{ font-size:{L["rotulo_size"]}; font-weight:700;
                 letter-spacing:{L["rotulo_tracking"]};
                 text-transform:uppercase; color:var(--muted);
                 margin-bottom:.5rem; }}
      h2 {{ font-size:{L["titular_size"]}; font-weight:{L["titular_peso"]};
            line-height:{L["titular_interlinea"]};
            letter-spacing:{L["titular_tracking"]}; margin:0 0 1rem;
            max-width:34ch; }}
      .fichas {{ display:flex; gap:1.5rem; margin:0 0 1.2rem; flex-wrap:wrap; }}
      .ficha {{ display:flex; gap:.8rem; align-items:center; }}
      .ficha img, .sin-tapa {{ width:{L["tapa_ancho"]}; height:{L["tapa_alto"]};
                               object-fit:cover;
                               border-radius:4px; border:1px solid var(--borde); }}
      .sin-tapa {{ display:flex; align-items:center; justify-content:center;
                   padding:6px; font-size:.62rem; text-align:center;
                   color:var(--muted); }}
      .dato {{ font-size:{L["ficha_dato_size"]}; font-weight:600;
               line-height:1.1; }}
      .tt {{ font-size:.9rem; font-weight:600; }}
      .et {{ font-size:.75rem; color:var(--muted); }}
      .puntos {{ font-size:{L["puntos_size"]};
                 line-height:{L["pie_interlinea"]}; max-width:80ch;
                 margin:1.1rem 0 1.4rem; padding-left:1.3rem; }}
      .puntos li {{ margin-bottom:.9rem; }}
      .puntos li::marker {{ color:var(--acento); font-weight:700; }}
      .nota {{ font-size:{L["pie_size"]}; line-height:{L["pie_interlinea"]};
               max-width:86ch;
               border-left:3px solid var(--acento); padding-left:.9rem;
               color:var(--ink2); }}
      .pie {{ display:flex; align-items:center; gap:.7rem; margin-top:1.6rem;
              padding-top:.7rem; border-top:1px solid var(--borde);
              font-size:{L["membrete_size"]}; color:var(--muted); }}
      .chapa {{ background:var(--rojo); color:#fff; padding:.14rem .5rem;
                border-radius:3px; font-weight:800;
                letter-spacing:{L["chapa_tracking"]};
                font-size:{L["chapa_size"]}; text-transform:uppercase; }}
      .firma {{ font-weight:600; color:var(--ink2); }}
      .periodo {{ margin-left:auto; }}
      .folio {{ position:absolute; top:38px; right:46px;
                font-size:{L["rotulo_size"]}; color:var(--muted);
                font-variant-numeric:tabular-nums; }}
      /* Una lámina por hoja al imprimir a PDF, que es como esto llega a ser
         un deck de verdad. */
      @media (max-width:600px) {{
        .lamina {{ padding:24px 16px 18px; }}
      }}
      @media print {{
        body {{ background:#fff; }}
        .lamina {{ margin:0; max-width:none; box-shadow:none;
                   page-break-after:always; break-after:page; min-height:19cm; }}
      }}
      @page {{ size: A4 landscape; margin: 10mm; }}
    """
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{esc(lg)}"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{esc(t("app_titulo", lg))} — {esc(theme.AUTOR)}</title>'
        f"<style>{estilo}</style>{_geometria_embebida()}</head>"
        f"<body>{''.join(cuerpo)}</body></html>"
    )
