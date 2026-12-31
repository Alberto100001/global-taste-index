"""Tests de la descarga en CSV de la tabla de títulos."""

from __future__ import annotations

import io

import pandas as pd
import pytest


@pytest.fixture
def datos():
    return pd.DataFrame({
        "titulo": ["Japón ñandú", "Bad Day", "Trinity"],
        "categoria": ["Films", "TV", "Films"],
        "semanas": [9, 4, 2],
        "paises": [90, 60, 30],
        "mejor_puesto": [1, 2, 3],
        "alcance": [0.9677, 0.645, float("nan")],
        "anio": [2026, 2025, float("nan")],
        "genero_principal": ["Drama", None, "Action"],
    })


def test_la_tabla_y_el_csv_salen_de_la_misma_funcion():
    """Si cada uno armara lo suyo, podrían dejar de coincidir en silencio.

    Nadie se enteraría hasta que alguien comparara el archivo con la
    pantalla en una reunión.
    """
    from pathlib import Path

    fuente = (Path(__file__).resolve().parents[1] / "app.py").read_text(
        encoding="utf-8"
    )
    assert fuente.count("_armar_tabla_titulos(") >= 3, (
        "la tabla o el CSV dejaron de usar el armado común"
    )


@pytest.mark.parametrize("lang", ["es", "en"])
def test_mismas_columnas_en_pantalla_y_en_el_archivo(datos, lang):
    from app import _armar_tabla_titulos

    pantalla = _armar_tabla_titulos(datos, lang, limite=400, crudo=False)
    archivo = _armar_tabla_titulos(datos, lang, limite=None, crudo=True)
    # Mismas columnas y mismo orden. Las horas cambian de unidad, y el
    # encabezado lo dice: en pantalla van en millones.
    from src.i18n import t
    esperadas = [t("eje_horas_millones", lang) if c == t("eje_horas", lang) else c
                 for c in archivo.columns]
    assert list(pantalla.columns) == esperadas


def test_la_tabla_de_la_pantalla_ordena_por_numero(datos):
    """Como texto, "9,8 M" quedaba después de "77,5 M"."""
    from app import _armar_tabla_titulos
    from src.i18n import t

    con_horas = datos.assign(horas_vistas=[9.8e6, 77.5e6, None][:len(datos)])
    pantalla = _armar_tabla_titulos(con_horas, "es", limite=400, crudo=False)
    for clave in ("eje_alcance_pico", "eje_horas_millones", "eje_anio"):
        columna = pantalla[t(clave, "es")]
        assert pd.api.types.is_numeric_dtype(columna), (clave, columna.dtype)


def test_el_archivo_lleva_todas_las_filas_y_la_pantalla_no(datos):
    """El tope de 400 es una concesión de la grilla, no una decisión de dato."""
    from app import _armar_tabla_titulos

    grande = pd.concat([datos] * 200, ignore_index=True)   # 600 filas
    pantalla = _armar_tabla_titulos(grande, "es", limite=400, crudo=False)
    archivo = _armar_tabla_titulos(grande, "es", limite=None, crudo=True)
    assert len(pantalla) == 400
    assert len(archivo) == 600


def test_los_numeros_del_archivo_son_numeros(datos):
    """«97,3%» en una celda no se puede sumar."""
    from app import _armar_tabla_titulos
    from src.i18n import t

    archivo = _armar_tabla_titulos(datos, "es", limite=None, crudo=True)
    alcance = archivo[t("eje_alcance_pico", "es")]
    assert pd.api.types.is_numeric_dtype(alcance), alcance.dtype
    # Cuatro decimales: muy por debajo de 1/93 = 1,08%, que es lo más fino
    # que el dato puede distinguir, y sin los dieciséis dígitos del float.
    assert alcance.iloc[0] == pytest.approx(96.77, abs=0.01)
    assert len(str(alcance.iloc[0]).split(".")[-1]) <= 4


def test_un_csv_en_castellano_abre_en_columnas_y_con_acentos(datos):
    """Dos trampas clásicas, las dos silenciosas.

    Con coma como separador, un Excel en español abre el archivo entero en
    una sola columna, porque para él la coma es el separador decimal. Y sin
    BOM lee el UTF-8 como ANSI: «Japón» sale «JapÃ³n». Ninguna de las dos
    da error; las dos hacen que el archivo parezca roto.
    """
    from app import _armar_tabla_titulos

    tabla = _armar_tabla_titulos(datos, "es", limite=None, crudo=True)
    texto = "\ufeff" + tabla.to_csv(index=False, sep=";", decimal=",")

    assert texto.startswith("\ufeff"), "sin BOM, Excel rompe los acentos"
    assert ";" in texto.splitlines()[0]
    assert "," not in texto.splitlines()[0], "la cabecera no puede llevar comas"
    # Y se relee entero, con los acentos intactos.
    vuelta = pd.read_csv(io.StringIO(texto), sep=";", decimal=",")
    assert len(vuelta) == len(datos)
    assert "Japón ñandú" in vuelta.iloc[:, 0].astype(str).tolist()


def test_en_ingles_el_separador_es_la_coma(datos):
    from app import _armar_tabla_titulos

    tabla = _armar_tabla_titulos(datos, "en", limite=None, crudo=True)
    texto = tabla.to_csv(index=False, sep=",", decimal=".")
    vuelta = pd.read_csv(io.StringIO(texto))
    assert len(vuelta) == len(datos)


def test_los_anios_no_salen_con_decimales(datos):
    """«2025,0» delata una columna de enteros que se volvió float.

    Pasa en cuanto hay un hueco: pandas promueve a float y escribe el «,0»
    en cada celda. Un año con decimales en la planilla de alguien es la
    clase de detalle que hace dudar del resto del archivo.
    """
    import io

    from app import _armar_tabla_titulos
    from src.i18n import t

    assert datos["anio"].isna().any(), "el fixture tiene que tener un hueco"
    tabla = _armar_tabla_titulos(datos, "es", limite=None, crudo=True)
    texto = tabla.to_csv(index=False, sep=";", decimal=",")
    columna = [
        l.split(";")[-1] for l in texto.splitlines()[1:] if l.strip()
    ]
    assert not any("," in c for c in columna), f"años con decimales: {columna}"
    assert "2025" in columna

    vuelta = pd.read_csv(io.StringIO(texto), sep=";", decimal=",")
    assert str(vuelta[t("eje_anio", "es")].dropna().iloc[0]).split(".")[0] == "2026"
