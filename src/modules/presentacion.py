"""Módulo Shiny: el tablero contado como presentación.

Siete láminas con el mismo dato que el tablero, no una copia exportada. Cada
titular se arma con las cifras del filtro activo, así que cambiar el período,
el mercado o el idioma reescribe la presentación entera. Es la diferencia
entre una presentación que se actualiza y una que se rehace a mano cada
semana —y la segunda, a las tres semanas, nadie la rehace.

## Por qué una lámina muestra un solo gráfico

El tablero existe para explorar: cinco fichas en una pantalla están bien
porque quien mira elige dónde detenerse. Una presentación existe para
**conducir**, y ahí el que elige es el que habla. Una lámina = una afirmación
= un gráfico. Lo que no entra en esa frase no entra en la lámina.

## El cierre no tiene gráfico

La última lámina son tres decisiones y una advertencia. Un gráfico ahí
competiría con lo único que uno quiere que quede: qué hacer con esto.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from faicons import icon_svg
from shiny import module, reactive, render, ui
from shinywidgets import output_widget, render_plotly

from src import charts, metrics, narrative
from src.i18n import pais_label, t

TOTAL_LAMINAS = 7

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
    if (boton) { e.preventDefault(); boton.click(); }
  });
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
class Lamina:
    """Lo que se dibuja. `figura` None es una lámina de puro texto."""

    rotulo: str
    titular: str
    pie: str
    figura: object | None = None
    puntos: list[str] = field(default_factory=list)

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
            # El widget es **uno solo** y cambia de contenido. Siete widgets,
            # uno por lámina, obligarían a calcular los siete gráficos para
            # mostrar el primero.
            ui.div(output_widget("figura", height="100%"), class_="lam-figura"),
            ui.output_ui("cierre"),
            class_="lam-cuerpo",
        ),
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
            ui.input_action_button(
                "pantalla", "", icon=icon_svg("expand", height="0.8em"),
                class_="btn btn-sm lam-pantalla",
            ),
            class_="lam-barra",
        ),
        id="gti-laminas",
        class_="lam-caja",
    )


def _extremos(ranking: pd.DataFrame, foco: str, n: int = 7) -> pd.DataFrame:
    """Las dos puntas del ranking, más el mercado del usuario.

    El tablero muestra los 93 países porque ahí se explora. Una lámina con 93
    barras mide 1.700 px: no es un argumento, es un anexo. Los extremos son
    el hallazgo; el medio no dice nada que las puntas no digan mejor.
    """
    if len(ranking) <= 2 * n + 1:
        return ranking
    recorte = pd.concat([ranking.head(n), ranking.tail(n)])
    if foco in set(ranking["pais"]) and foco not in set(recorte["pais"]):
        recorte = pd.concat([recorte, ranking[ranking["pais"] == foco]])
    return recorte.drop_duplicates(subset="pais")


def _pct(valor, lang: str, dec: int = 0) -> str:
    return metrics.fmt_pct(valor, dec, lang) if valor is not None else "—"


def _veces(valor, lang: str) -> str:
    return f"{metrics._miles(valor, 1, lang)}×" if valor is not None else "—"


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
    def hechos() -> dict:
        ranking = ranking_filtrado()
        if ranking.empty:
            return {"vacio": True}
        return narrative.hallazgos(ranking, datos()[1], datos()[2], lang())

    @reactive.calc
    def afinidad_df() -> pd.DataFrame:
        return metrics.afinidad_por_titulo(base(), mercado())

    @reactive.calc
    def gemelos_df() -> pd.DataFrame:
        return metrics.mercados_gemelos(base(), mercado())

    @reactive.calc
    def curva_df() -> pd.DataFrame:
        return metrics.curva_de_vida(ranking_filtrado())

    @reactive.calc
    def lamina() -> Lamina:
        lg = lang()
        i = indice()
        h = hechos()
        paleta = tk()
        pais = pais_label(mercado(), lg)
        sem = semanas_filtro()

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
            return Lamina(
                rotulo=t("app_subtitulo", lg),
                titular=t("app_titulo", lg),
                pie=t(
                    "lam_0_pie", lg,
                    periodo=periodo,
                    paises=metrics.fmt_entero(h.get("paises"), lg),
                    semanas=metrics.fmt_entero(h.get("semanas"), lg),
                    titulo=lider.get("titulo", "—"),
                    pct=_pct((lider.get("alcance") or 0) * 100, lg),
                ),
            )

        if i == 1:
            # El titular sale del MISMO frame que dibuja la barra. Antes venía
            # de `hallazgos` —presencia en el Top 10, 90 países— mientras el
            # gráfico contaba primeros puestos, 64. Dos cifras ciertas, una al
            # lado de la otra, que se leían como un error.
            ultima = base()[base()["semana"] == base()["semana"].max()]
            primeros = ultima[ultima["puesto"] == 1]
            conteo = (
                primeros.groupby("titulo", observed=True)["pais"]
                .nunique().sort_values(ascending=False)
            )
            return Lamina(
                rotulo=t("lam_1_rotulo", lg),
                titular=(
                    t("lam_1_titular", lg,
                      titulo=str(conteo.index[0]),
                      paises=int(conteo.iloc[0]),
                      total=int(ultima["pais"].nunique()))
                    if len(conteo) else t("lam_sin_datos", lg)
                ),
                pie=t("lam_1_pie", lg,
                      distintos=h.get("lideres_distintos", "—"),
                      de_uno=h.get("lideres_de_un_pais", "—")),
                figura=charts.lideres_por_pais(primeros, paleta, lg),
            )

        if i == 2:
            g = h.get("gusto") or {}
            alto, bajo = g.get("mas_propio") or {}, g.get("mas_global") or {}
            return Lamina(
                rotulo=t("lam_2_rotulo", lg),
                titular=t(
                    "lam_2_titular", lg,
                    alto=alto.get("pais", "—"),
                    i_alto=metrics._miles(alto.get("indice"), 3, lg),
                    bajo=bajo.get("pais", "—"),
                    i_bajo=metrics._miles(bajo.get("indice"), 3, lg),
                ),
                pie=t("lam_2_pie", lg),
                figura=charts.ranking_gusto(_extremos(
                    metrics.ranking_paises_por_gusto(base()), mercado()
                ), paleta, lg, destacados={mercado()}),
            )

        if i == 3:
            af = afinidad_df()
            arriba = af.iloc[0] if len(af) else None
            abajo = af.iloc[-1] if len(af) else None
            return Lamina(
                rotulo=t("lam_3_rotulo", lg, pais=pais),
                titular=(
                    t("lam_3_titular", lg,
                      arriba=str(arriba["titulo"]),
                      x_arriba=_veces(float(arriba["afinidad"]), lg),
                      abajo=str(abajo["titulo"]),
                      x_abajo=_veces(float(abajo["afinidad"]), lg),
                      pais=pais)
                    if arriba is not None else t("lam_sin_datos", lg)
                ),
                pie=t("lam_3_pie", lg),
                figura=charts.afinidad(af, paleta, lg),
            )

        if i == 4:
            gem = gemelos_df()
            cerca = gem.iloc[0] if len(gem) else None
            lejos = gem.iloc[-1] if len(gem) else None
            return Lamina(
                rotulo=t("lam_4_rotulo", lg),
                titular=(
                    t("lam_4_titular", lg,
                      pais=pais,
                      gemelo=pais_label(str(cerca["pais"]), lg),
                      pct_alto=_pct(float(cerca["solapamiento"]), lg),
                      lejano=pais_label(str(lejos["pais"]), lg),
                      pct_bajo=_pct(float(lejos["solapamiento"]), lg))
                    if cerca is not None else t("lam_sin_datos", lg)
                ),
                pie=t("lam_4_pie", lg),
                figura=charts.mercados_gemelos(gem, paleta, lg),
            )

        if i == 5:
            c = curva_df()
            s2 = float(c.iloc[1]["supervivencia"]) if len(c) > 1 else None
            fin = c.iloc[-1] if len(c) else None
            return Lamina(
                rotulo=t("lam_5_rotulo", lg),
                titular=(
                    t("lam_5_titular", lg,
                      s2=_pct(s2, lg),
                      s_fin=_pct(float(fin["supervivencia"]), lg),
                      n_fin=int(fin["semana_de_vida"]))
                    if fin is not None else t("lam_sin_datos", lg)
                ),
                pie=t("lam_5_pie", lg),
                figura=charts.curva_de_vida(c, paleta, lg),
            )

        # Cierre. Sin gráfico: las tres decisiones son lo único que tiene que
        # quedar, y un gráfico acá competiría con ellas.
        g = h.get("gusto") or {}
        alto = (g.get("mas_propio") or {}).get("pais", "—")
        gem = gemelos_df()
        cerca = pais_label(str(gem.iloc[0]["pais"]), lg) if len(gem) else "—"
        af = afinidad_df()
        titulo_af = str(af.iloc[0]["titulo"]) if len(af) else "—"
        c = curva_df()
        s2 = _pct(float(c.iloc[1]["supervivencia"]), lg) if len(c) > 1 else "—"
        return Lamina(
            rotulo=t("lam_6_rotulo", lg),
            titular=t("lam_6_titular", lg),
            puntos=[
                # Cuando el mercado elegido ES el de gusto más propio, la
                # frase larga decía "Japón ... en Japón". Es la misma
                # decisión; sólo cambia cómo se dice.
                t("lam_6_p1_mismo" if alto == pais else "lam_6_p1", lg,
                  pais=alto, titulo=titulo_af, mercado=pais),
                t("lam_6_p2", lg, pais=pais, gemelo=cerca),
                t("lam_6_p3", lg, s2=s2),
            ],
            pie=t("lam_6_pie", lg, cobertura=_pct(h.get("cobertura"), lg, 1)),
        )

    # ----------------------------------------------------------------- #
    # Lo que se dibuja
    # ----------------------------------------------------------------- #
    @render.ui
    def encabezado():
        lam = lamina()
        return ui.div(
            ui.div(lam.rotulo, class_="lam-rotulo"),
            ui.div(lam.titular, class_="lam-titular"),
            class_="lam-texto",
        )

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
        alto = "0px" if lam.figura is None else lam.alto
        bloques.append(
            ui.tags.style(f"#gti-laminas .lam-figura {{ height: {alto}; }}")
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
