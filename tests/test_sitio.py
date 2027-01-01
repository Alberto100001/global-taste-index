"""El link de producción abre la página de inicio y Netflix es una sección."""

from __future__ import annotations

import asyncio

import pytest

from src import config
from src.i18n import TEXTOS


def _pedir(ruta: str, consulta: str = "", raiz: str = "") -> tuple[int, str]:
    """Un GET por ASGI, sin levantar un servidor."""
    import app

    salida = []

    async def recibir():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def enviar(mensaje):
        salida.append(mensaje)

    asyncio.run(app.app({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "GET", "scheme": "http", "path": raiz + ruta, "root_path": raiz,
        "raw_path": (raiz + ruta).encode(), "query_string": consulta.encode(),
        "headers": [(b"host", b"prueba")], "client": ("127.0.0.1", 1),
        "server": ("prueba", 80),
    }, recibir, enviar))
    cuerpo = b"".join(m.get("body", b"") for m in salida if m["type"] == "http.response.body")
    return salida[0]["status"], cuerpo.decode("utf-8")


@pytest.fixture
def con_inicio(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<html><body>INICIO</body></html>", encoding="utf-8")
    monkeypatch.setattr(config, "CARPETA_INICIO", tmp_path)
    monkeypatch.setattr(config, "HAY_INICIO", True)
    monkeypatch.setattr(config, "HAY_COCINA", False)
    monkeypatch.setattr(config, "HAY_ESCUELAS", False)


@pytest.mark.parametrize("raiz", ["", "/produccion"])
@pytest.mark.parametrize("consulta", ["", "lang=es", "ver=otra"])
def test_la_direccion_sola_abre_el_inicio(con_inicio, raiz, consulta):
    estado, html = _pedir("/", consulta, raiz)
    assert estado == 200 and "INICIO" in html
    assert 'data-netflix="./?ver=netflix"' in html


@pytest.mark.parametrize("consulta,idioma", [
    ("ver=netflix", "en"), ("ver=netflix&lang=es", "es"), ("ver=netflix&lang=zz", "en"),
])
def test_netflix_abre_en_el_idioma_pedido(con_inicio, consulta, idioma):
    estado, html = _pedir("/", consulta)
    assert estado == 200 and "INICIO" not in html
    assert f'<option value="{idioma}" selected' in html


COCINA = """<html><head><link rel="stylesheet" href="estilo.css?v=1"></head><body>
<a href="#/datos">COCINA</a>
<script src="datos.js?v=1"></script>
<script>/* en la PC */ document.write('<script src="muestra.js"><\\/script>');</script>
<script src="app.js?v=1"></script>
</body></html>"""


def test_la_cocina_tambien_esta_adentro(con_inicio, tmp_path, monkeypatch):
    carpeta = tmp_path / "cocina"
    carpeta.mkdir()
    (carpeta / "index.html").write_text(COCINA, encoding="utf-8")
    monkeypatch.setattr(config, "CARPETA_COCINA", carpeta)
    monkeypatch.setattr(config, "HAY_COCINA", True)
    assert 'data-cocina="./?ver=cocina"' in _pedir("/")[1]
    html = _pedir("/", "ver=cocina&lang=es")[1]
    assert "COCINA" in html and 'src="cocina/app.js?v=1"' in html
    assert 'href="cocina/estilo.css?v=1"' in html and 'href="#/datos"' in html
    # los precios del robot primero, la copia después
    assert html.index("que-cocino/datos.js") < html.index("cocina/datos.js")


def test_las_escuelas_tambien_estan_adentro(con_inicio, tmp_path, monkeypatch):
    assert "data-escuelas" not in _pedir("/")[1]
    carpeta = tmp_path / "escuelas"
    carpeta.mkdir()
    (carpeta / "index.html").write_text(COCINA.replace("COCINA", "AULA"), encoding="utf-8")
    monkeypatch.setattr(config, "CARPETA_ESCUELAS", carpeta)
    monkeypatch.setattr(config, "HAY_ESCUELAS", True)
    assert 'data-escuelas="./?ver=escuelas"' in _pedir("/")[1]
    html = _pedir("/", "ver=escuelas&lang=es")[1]
    assert "AULA" in html and 'src="escuelas/app.js?v=1"' in html and 'data-inicio="./?"' in html
    assert html.index("github.io/escuelas/datos.js") < html.index('"escuelas/datos.js')


def test_las_opiniones_sin_permiso_no_salen_de_la_pc(con_inicio, tmp_path, monkeypatch):
    carpeta = tmp_path / "cocina"
    carpeta.mkdir()
    (carpeta / "index.html").write_text(COCINA, encoding="utf-8")
    monkeypatch.setattr(config, "CARPETA_COCINA", carpeta)
    monkeypatch.setattr(config, "HAY_COCINA", True)
    assert "muestra.js" not in _pedir("/", "ver=cocina")[1]
    assert not (config.APP_DIR / "cocina" / "muestra.js").exists()


def test_sin_la_copia_del_inicio_abre_el_tablero(monkeypatch):
    monkeypatch.setattr(config, "HAY_INICIO", False)
    assert 'id="lang"' in _pedir("/")[1]


def test_espanol_neutro():
    """Lo lee gente de varios países: ni «tenés» ni «ampliá» ni «acá»."""
    import re
    no = re.compile(r"\b(?:vos|acá|recién|plata|fijate|[a-zñ]+(?:ás|és|ís|[áéí]))\b", re.I)
    permitidas = set("más además detrás después país así está esté inglés interés "
                     "ahí aquí través sí qué demás estás revés".split())
    malas = {(k, m) for k, v in TEXTOS["es"].items() if isinstance(v, str)
             for m in no.findall(v) if m.lower() not in permitidas}
    assert not malas
