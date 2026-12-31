"""El empaquetado se niega antes de publicar dato peor que el que ya está.

Esta verificación corre en dos lugares —la PC de Alberto y el bot de GitHub
Actions— y es la única cosa entre "el ETL se cortó a la mitad" y "el tablero
publicado perdió dos años de historia sin que nadie lo note". Por eso vive en
un módulo solo y por eso tiene tests propios.
"""
from __future__ import annotations

import io
import json
import zipfile

import pandas as pd
import pytest

from src import config
from src.etl import empaquetar


def _zip_publicado(filas: int) -> bytes:
    man = {"generado_en": "2026-12-13T00:00:00+00:00",
           "pasos": {"ranking_paises": {"filas": filas}}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifest.json", json.dumps(man))
    return buf.getvalue()


@pytest.fixture
def procesados(monkeypatch, tmp_path):
    """Un data/processed de mentira con los cuatro archivos y N filas."""
    carpeta = tmp_path / "processed"
    carpeta.mkdir()

    def armar(filas: int):
        df = pd.DataFrame({"a": range(max(filas, 1))})
        for n in ("ranking_paises.parquet", "ranking_global.parquet",
                  "titulos.parquet"):
            df.to_parquet(carpeta / n, index=False)
        (carpeta / "manifest.json").write_text(json.dumps({
            "generado_en": "2026-12-20T00:00:00+00:00",
            "pasos": {"ranking_paises": {"filas": filas}},
        }), encoding="utf-8")

    monkeypatch.setattr(config, "PROCESSED_DIR", carpeta)
    monkeypatch.setattr(config, "MANIFEST_JSON", carpeta / "manifest.json")
    return armar


def test_empaqueta_cuando_el_dato_crecio(procesados, monkeypatch, tmp_path):
    procesados(530_900)
    monkeypatch.setattr(empaquetar, "_descargar_publicado",
                        lambda url: _zip_publicado(530_800))
    destino = tmp_path / "gti-datos.zip"
    assert empaquetar.main(["--comparar-con", "https://ejemplo/x.zip",
                            "--destino", str(destino)]) == 0
    assert destino.exists()
    with zipfile.ZipFile(destino) as z:
        assert sorted(z.namelist()) == sorted(
            ["manifest.json", "ranking_global.parquet",
             "ranking_paises.parquet", "titulos.parquet"])


def test_el_modelo_va_en_el_paquete(procesados, tmp_path):
    procesados(10)
    (config.PROCESSED_DIR / "modelo.json").write_text("{}", encoding="utf-8")
    with zipfile.ZipFile(empaquetar.empaquetar(tmp_path / "x.zip")) as z:
        assert "modelo.json" in z.namelist()


def test_se_niega_si_el_dato_encogio(procesados, monkeypatch, tmp_path):
    """El caso que importa: un ETL cortado a la mitad.

    Netflix sólo agrega semanas. Menos filas no es una semana floja; es una
    corrida rota. Si esto se publicara, el tablero perdería historia.
    """
    procesados(400_000)
    monkeypatch.setattr(empaquetar, "_descargar_publicado",
                        lambda url: _zip_publicado(530_800))
    destino = tmp_path / "gti-datos.zip"
    assert empaquetar.main(["--comparar-con", "https://ejemplo/x.zip",
                            "--destino", str(destino)]) == 1
    assert not destino.exists()  # y no deja nada a medio armar


def test_publica_aunque_no_haya_semana_nueva(procesados, monkeypatch, tmp_path):
    """Mismas filas igual se publica: el cruce con TMDB sí se movió.

    De ahí salen las tapas del landing. Un título estrenado el martes puede
    no tener póster hasta el jueves.
    """
    procesados(530_800)
    monkeypatch.setattr(empaquetar, "_descargar_publicado",
                        lambda url: _zip_publicado(530_800))
    destino = tmp_path / "gti-datos.zip"
    assert empaquetar.main(["--comparar-con", "https://ejemplo/x.zip",
                            "--destino", str(destino)]) == 0


def test_la_primera_vez_no_hay_piso(procesados, monkeypatch, tmp_path):
    """En la primera corrida el Release todavía no existe: 404, y se sigue.

    Que no se pueda leer el paquete anterior no puede impedir publicar el
    nuevo; lo que hace es quedarse sin piso, y el log lo dice.
    """
    procesados(530_800)

    def _no_existe(url):
        raise OSError("404")

    monkeypatch.setattr(empaquetar, "_descargar_publicado", _no_existe)
    destino = tmp_path / "gti-datos.zip"
    assert empaquetar.main(["--comparar-con", "https://ejemplo/x.zip",
                            "--destino", str(destino)]) == 0
    assert destino.exists()


def test_sin_dato_local_no_empaqueta(procesados, tmp_path):
    procesados(0)
    destino = tmp_path / "gti-datos.zip"
    assert empaquetar.main(["--sin-piso", "--destino", str(destino)]) == 1
    assert not destino.exists()


def test_falta_un_archivo_del_etl(procesados, monkeypatch, tmp_path):
    procesados(530_800)
    (config.PROCESSED_DIR / "titulos.parquet").unlink()
    with pytest.raises(FileNotFoundError, match="titulos.parquet"):
        empaquetar.empaquetar(tmp_path / "gti-datos.zip")


def test_el_paquete_que_arma_lo_acepta_la_app(monkeypatch, tmp_path):
    """Las dos puntas del circuito, cerradas.

    No alcanza con que el empaquetado funcione: lo que arma tiene que pasar
    los seis controles que la app le hace al bajarlo. Si alguien cambia la
    lista de archivos de un lado y no del otro, este test se cae.
    """
    from src import datos_remotos

    paises = pd.DataFrame({
        "semana": ["2026-12-13"], "pais": ["Argentina"], "pais_iso2": ["AR"],
        "categoria": ["Films"], "puesto": [1], "titulo": ["T0"],
    })
    globales = pd.DataFrame({
        "semana": ["2026-12-13"], "categoria": ["Films"], "puesto": [1],
        "titulo": ["T0"], "horas_vistas": [10],
    })
    titulos = pd.DataFrame({
        "titulo": ["T0"], "categoria": ["Films"], "apariciones": [1],
        "paises": [1], "tmdb_id": [1],
    })
    carpeta = tmp_path / "processed"
    carpeta.mkdir()
    paises.to_parquet(carpeta / "ranking_paises.parquet", index=False)
    globales.to_parquet(carpeta / "ranking_global.parquet", index=False)
    titulos.to_parquet(carpeta / "titulos.parquet", index=False)
    (carpeta / "manifest.json").write_text(json.dumps({
        "generado_en": "2026-12-20T00:00:00+00:00",
        "pasos": {"ranking_paises": {"filas": 1}},
    }), encoding="utf-8")
    monkeypatch.setattr(config, "PROCESSED_DIR", carpeta)

    destino = empaquetar.empaquetar(tmp_path / "gti-datos.zip")
    monkeypatch.setattr(datos_remotos, "_filas_del_bundle", lambda: 0)
    man = datos_remotos.verificar(destino.read_bytes())
    assert man["generado_en"].startswith("2026-12-20")
