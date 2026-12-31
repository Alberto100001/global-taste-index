"""El dato remoto se verifica antes de usarse, o no se usa.

Cada test de acá es un modo de falla que el dato publicado aparte puede tener
en la vida real. La regla que se está probando es una sola: **la app nunca
sirve un paquete que no pasó los controles**, y cuando cae al del bundle lo
dice. Un paquete roto que entra en silencio es peor que no actualizar nunca:
el tablero sigue dibujando, con números que no son.
"""
from __future__ import annotations

import io
import json
import zipfile

import pandas as pd
import pytest

from src import config, datos_remotos


# --------------------------------------------------------------------------- #
# Paquetes de prueba
# --------------------------------------------------------------------------- #
def _parquet(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


def _paquete(filas: int = 100, **cambios) -> bytes:
    """Un zip con los cuatro archivos, como lo arma `actualizar.ps1`."""
    paises = pd.DataFrame({
        "semana": ["2026-12-13"] * filas,
        "pais": ["Argentina"] * filas,
        "pais_iso2": ["AR"] * filas,
        "categoria": ["Films"] * filas,
        "puesto": list(range(1, filas + 1)),
        "titulo": [f"T{i}" for i in range(filas)],
        "semanas_en_top10": [1] * filas,
        "clave": [f"k{i}" for i in range(filas)],
    })
    globales = pd.DataFrame({
        "semana": ["2026-12-13"], "categoria": ["Films"], "puesto": [1],
        "titulo": ["T0"], "horas_vistas": [10], "clave": ["k0"],
    })
    titulos = pd.DataFrame({
        "titulo": ["T0"], "categoria": ["Films"], "apariciones": [1],
        "paises": [1], "tmdb_id": [1],
    })
    man = {"generado_en": "2026-12-18T00:00:00+00:00",
           "pasos": {"ranking_paises": {"filas": filas}}}

    contenido = {
        "ranking_paises.parquet": _parquet(paises),
        "ranking_global.parquet": _parquet(globales),
        "titulos.parquet": _parquet(titulos),
        "manifest.json": json.dumps(man).encode("utf-8"),
    }
    contenido.update({k: v for k, v in cambios.items() if v is not None})
    for k, v in cambios.items():
        if v is None:
            contenido.pop(k, None)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nombre, datos in contenido.items():
            z.writestr(nombre, datos)
    return buf.getvalue()


@pytest.fixture
def sin_piso(monkeypatch):
    """Sin manifest de bundle con el que comparar: el piso de filas no aplica."""
    monkeypatch.setattr(datos_remotos, "_filas_del_bundle", lambda: 0)


# --------------------------------------------------------------------------- #
# Lo que tiene que pasar
# --------------------------------------------------------------------------- #
def test_un_paquete_bueno_pasa(sin_piso):
    man = datos_remotos.verificar(_paquete())
    assert man["generado_en"].startswith("2026-12-18")


_MODELO = {c: [] for c in datos_remotos.CLAVES_MODELO}


def test_el_modelo_viaja_con_el_dato(sin_piso, monkeypatch, tmp_path):
    """El bot lo reentrenaba cada semana y la app mostraba el del deploy."""
    monkeypatch.setattr(config, "REMOTO_DIR", tmp_path / "remoto")
    crudo = _paquete(**{"modelo.json": json.dumps(_MODELO).encode("utf-8")})
    datos_remotos.verificar(crudo)
    datos_remotos._guardar(crudo, config.REMOTO_DIR)
    ruta = datos_remotos.rutas(datos_remotos.Origen(fuente="remoto"))["modelo.json"]
    assert ruta == config.REMOTO_DIR / "modelo.json" and ruta.exists()


def test_un_paquete_sin_modelo_sigue_sirviendo(sin_piso, monkeypatch, tmp_path):
    """Los publicados antes no lo traen: se usa el del bundle."""
    monkeypatch.setattr(config, "REMOTO_DIR", tmp_path / "remoto")
    datos_remotos.verificar(_paquete())
    datos_remotos._guardar(_paquete(), config.REMOTO_DIR)
    ruta = datos_remotos.rutas(datos_remotos.Origen(fuente="remoto"))["modelo.json"]
    assert ruta == config.PROCESSED_DIR / "modelo.json"


@pytest.mark.parametrize("malo", [b"{no es json", b"[]", b'{"variables": []}'])
def test_un_modelo_roto_se_rechaza(sin_piso, malo):
    with pytest.raises(datos_remotos.DatoInvalido, match="modelo"):
        datos_remotos.verificar(_paquete(**{"modelo.json": malo}))


# --------------------------------------------------------------------------- #
# Lo que NO tiene que pasar
# --------------------------------------------------------------------------- #
def test_un_html_de_error_no_pasa_por_dato(sin_piso):
    """Drive y Google Docs devuelven 200 con una página de error.

    Sin este control, `is_zipfile` también lo rechazaría, pero el motivo que
    vería Alberto sería "no es un zip" en vez de "revisá el link".
    """
    with pytest.raises(datos_remotos.DatoInvalido, match="HTML"):
        datos_remotos.verificar(b"<!DOCTYPE html><html>No existe</html>")


def test_lo_que_no_es_un_zip_se_rechaza(sin_piso):
    with pytest.raises(datos_remotos.DatoInvalido, match="no es un zip"):
        datos_remotos.verificar(b"PK\x00\x00 basura que no es un zip")


def test_un_xlsx_no_sirve_como_paquete(sin_piso):
    """Un .xlsx ES un zip, así que `is_zipfile` lo deja pasar.

    Es el caso que de verdad puede ocurrir: pegar el link de un Google Sheets
    publicado (`/pub?output=xlsx`) en vez del de un archivo de Drive. El zip es
    válido; lo que no está son los cuatro archivos.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook/>")
    with pytest.raises(datos_remotos.DatoInvalido, match="faltan en el zip"):
        datos_remotos.verificar(buf.getvalue())


def test_falta_un_archivo(sin_piso):
    roto = _paquete(**{"titulos.parquet": None})
    with pytest.raises(datos_remotos.DatoInvalido, match="titulos.parquet"):
        datos_remotos.verificar(roto)


def test_un_archivo_de_mas_no_entra(sin_piso):
    """La lista de nombres es blanca, no negra.

    El 2026-12-17 un barrido de carpeta mandó el .env al servidor. Un paquete
    que trae algo que no se pidió se rechaza entero, no se filtra.
    """
    con_sorpresa = _paquete(**{".env": b"TMDB_API_KEY=loquesea"})
    with pytest.raises(datos_remotos.DatoInvalido, match="de más"):
        datos_remotos.verificar(con_sorpresa)


def test_un_zip_con_rutas_se_rechaza(sin_piso):
    """Zip-slip: un nombre con `..` escribiría fuera de la carpeta de destino.

    No hay un control de rutas aparte, y no hace falta: la lista de nombres es
    blanca. `../../app.py` no está entre los cuatro esperados, así que el
    paquete se rechaza entero y ese nombre no se lee nunca.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../../app.py", "print('te hackee')")
    with pytest.raises(datos_remotos.DatoInvalido):
        datos_remotos.verificar(buf.getvalue())


def test_un_zip_con_los_cuatro_mas_una_ruta_tambien_se_rechaza(sin_piso):
    """Ni siquiera con los cuatro buenos adentro: lo que sobra, sobra."""
    con_ruta = _paquete(**{"../../app.py": b"print('te hackee')"})
    with pytest.raises(datos_remotos.DatoInvalido, match="de más"):
        datos_remotos.verificar(con_ruta)


def test_un_manifest_ilegible_se_rechaza(sin_piso):
    roto = _paquete(**{"manifest.json": b"{esto no es json"})
    with pytest.raises(datos_remotos.DatoInvalido, match="no se entiende"):
        datos_remotos.verificar(roto)


def test_menos_filas_que_el_bundle_se_rechaza(monkeypatch):
    """El histórico de Netflix sólo crece.

    Una corrida que devuelve menos filas no es una semana floja: es un ETL que
    se cortó a la mitad, o una fuente que cambió de forma. Publicar eso borra
    historia del tablero sin que nadie lo note.
    """
    monkeypatch.setattr(datos_remotos, "_filas_del_bundle", lambda: 500_000)
    with pytest.raises(datos_remotos.DatoInvalido, match="sólo crece"):
        datos_remotos.verificar(_paquete(filas=100))


def test_el_manifest_tiene_que_coincidir_con_el_parquet(sin_piso):
    """Si el manifest dice 100 filas y el parquet trae 50, uno de los dos miente."""
    mentiroso = _paquete(filas=100, **{
        "manifest.json": json.dumps(
            {"generado_en": "x", "pasos": {"ranking_paises": {"filas": 999}}}
        ).encode("utf-8")
    })
    with pytest.raises(datos_remotos.DatoInvalido, match="el parquet trae"):
        datos_remotos.verificar(mentiroso)


def test_una_columna_que_falta_se_caza_al_arrancar(sin_piso):
    """Una columna renombrada rompe la app a mitad de un gráfico, no al arrancar.

    Ese es el peor momento posible: el tablero ya se mostró, alguien lo está
    usando, y se cae al tocar un filtro. Acá se caza antes de servir el dato.
    """
    sin_puesto = pd.DataFrame({
        "semana": ["2026-12-13"], "pais": ["Argentina"], "pais_iso2": ["AR"],
        "categoria": ["Films"], "titulo": ["T0"],  # sin `puesto`
    })
    roto = _paquete(filas=1, **{"ranking_paises.parquet": _parquet(sin_puesto)})
    with pytest.raises(datos_remotos.DatoInvalido, match="puesto"):
        datos_remotos.verificar(roto)


def test_un_parquet_vacio_se_rechaza(sin_piso):
    vacio = pd.DataFrame({
        "titulo": [], "categoria": [], "apariciones": [], "paises": [], "tmdb_id": [],
    })
    roto = _paquete(**{"titulos.parquet": _parquet(vacio)})
    with pytest.raises(datos_remotos.DatoInvalido, match="vacío"):
        datos_remotos.verificar(roto)


# --------------------------------------------------------------------------- #
# Que una falla NO tumbe la app
# --------------------------------------------------------------------------- #
def test_sin_link_no_intenta_nada(monkeypatch):
    monkeypatch.setattr(config, "DATOS_REMOTOS", True)
    monkeypatch.setattr(config, "DATOS_URL", "")
    origen = datos_remotos.sincronizar()
    assert not origen.es_remoto
    assert "link" in origen.motivo


def test_apagado_no_intenta_nada(monkeypatch):
    monkeypatch.setattr(config, "DATOS_REMOTOS", False)
    monkeypatch.setattr(config, "DATOS_URL", "https://ejemplo/x.zip")
    assert not datos_remotos.sincronizar().es_remoto


def test_la_red_caida_no_tumba_la_app(monkeypatch):
    """Sin internet la app arranca igual, con el dato del bundle."""
    monkeypatch.setattr(config, "DATOS_REMOTOS", True)
    monkeypatch.setattr(config, "DATOS_URL", "https://ejemplo/x.zip")

    def _explota(url):
        raise OSError("no hay red")

    monkeypatch.setattr(datos_remotos, "_descargar", _explota)
    origen = datos_remotos.sincronizar()
    assert not origen.es_remoto
    assert "no se pudo bajar" in origen.motivo


def test_un_paquete_roto_deja_el_bundle_en_pie(monkeypatch):
    monkeypatch.setattr(config, "DATOS_REMOTOS", True)
    monkeypatch.setattr(config, "DATOS_URL", "https://ejemplo/x.zip")
    monkeypatch.setattr(datos_remotos, "_descargar", lambda url: b"no es un zip")
    origen = datos_remotos.sincronizar()
    assert origen.fuente == "bundle"
    assert origen.motivo  # y queda dicho por qué


def test_un_paquete_bueno_se_guarda_y_se_lee_de_ahi(monkeypatch, tmp_path):
    """El camino feliz completo: baja, verifica, escribe, y apunta ahí."""
    monkeypatch.setattr(config, "DATOS_REMOTOS", True)
    monkeypatch.setattr(config, "DATOS_URL", "https://ejemplo/x.zip")
    monkeypatch.setattr(config, "REMOTO_DIR", tmp_path / "remoto")
    monkeypatch.setattr(datos_remotos, "_filas_del_bundle", lambda: 0)
    monkeypatch.setattr(datos_remotos, "_descargar", lambda url: _paquete(filas=7))

    rutas, origen = datos_remotos.preparar()
    assert origen.es_remoto
    assert all(p.exists() for p in rutas.values())
    assert len(pd.read_parquet(rutas["ranking_paises.parquet"])) == 7


def test_no_queda_nada_a_medias_si_falla_al_escribir(monkeypatch, tmp_path):
    """Una escritura cortada no puede dejar media carpeta que después se lea."""
    destino = tmp_path / "remoto"
    destino.mkdir()
    (destino / "ranking_paises.parquet").write_bytes(b"dato viejo pero entero")

    monkeypatch.setattr(config, "DATOS_REMOTOS", True)
    monkeypatch.setattr(config, "DATOS_URL", "https://ejemplo/x.zip")
    monkeypatch.setattr(config, "REMOTO_DIR", destino)
    monkeypatch.setattr(datos_remotos, "_filas_del_bundle", lambda: 0)
    monkeypatch.setattr(datos_remotos, "_descargar", lambda url: _paquete())

    def _muere(crudo, dest):
        raise OSError("se lleno el disco")

    monkeypatch.setattr(datos_remotos, "_guardar", _muere)
    origen = datos_remotos.sincronizar()
    assert origen.fuente == "bundle"
    # La carpeta anterior sigue como estaba: no se tocó antes de verificar.
    assert (destino / "ranking_paises.parquet").read_bytes() == b"dato viejo pero entero"


# --------------------------------------------------------------------------- #
# El panel de trazabilidad sólo lista fuentes
# --------------------------------------------------------------------------- #
def test_la_tabla_de_fuentes_ignora_los_pasos_derivados():
    """Un paso sin fuente no es una fuente, y no va a la tabla.

    El 2026-12-18, la primera corrida del bot reentreno el modelo y sumo
    `pasos.modelo` al manifest. Ese paso no tiene fuente, ni filas, ni fecha
    de obtencion: salia en produccion como una fila de tres guiones, en un
    panel cuyo argumento entero es que cada numero es rastreable.
    """
    from src.modules.data_quality import fuentes_del_manifest

    man = {"pasos": {
        "ranking_paises": {"fuente": "Netflix Tudum", "filas": 530800},
        "enriquecimiento": {"fuente": "TMDB", "cruzados": 11843},
        # Tal cual lo deja el ETL: cuatro metricas y ninguna fuente.
        "modelo": {"auc_prueba": 0.8138, "accuracy_prueba": 0.7386,
                   "accuracy_tonta": 0.5992, "semanas_prueba": 52},
    }}
    assert [c for c, _ in fuentes_del_manifest(man)] == [
        "ranking_paises", "enriquecimiento"]


def test_un_paso_derivado_nuevo_queda_fuera_solo():
    """El filtro es por forma, no por nombre.

    Si manana el ETL anota `pasos.lo_que_sea` sin fuente, no hay que acordarse
    de venir a agregarlo a una lista negra.
    """
    from src.modules.data_quality import fuentes_del_manifest

    man = {"pasos": {"algo_que_no_existe_todavia": {"n": 3},
                     "netflix": {"fuente": "Netflix Tudum"}}}
    assert [c for c, _ in fuentes_del_manifest(man)] == ["netflix"]


def test_un_manifest_vacio_no_rompe_la_tabla():
    from src.modules.data_quality import fuentes_del_manifest

    assert fuentes_del_manifest({}) == []
    assert fuentes_del_manifest({"pasos": None}) == []
