"""Prueba de integración: el flujo completo Bronce -> Plata -> Oro -> publicación sobre una COPIA de Bronce.

Corre en una carpeta temporal, así que nunca modifica los datos del repositorio. Es la prueba que
respalda el criterio de reproducibilidad del Sello TDL: con el mismo Bronce, el pipeline produce
la misma capa oro que está publicada.
"""
import pathlib
import shutil
import sys

import pandas as pd
import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import geo
import linaje
import oro
import pipeline
import plata  # noqa: E402
import publicar


@pytest.fixture(scope="module")
def copia(tmp_path_factory):
    destino = tmp_path_factory.mktemp("tdl")
    shutil.copytree(RAIZ / "datos" / "bronce", destino / "datos" / "bronce")
    shutil.copytree(RAIZ / "config", destino / "config")
    (destino / "docs" / "E2").mkdir(parents=True)
    p = plata.ejecutar(destino)
    o = oro.ejecutar(destino)
    g = geo.ejecutar(destino, con_mapa=False)
    pub = publicar.ejecutar(destino)
    return destino, p, o, g, pub


def test_puerta_de_calidad_cuadra(copia):
    _, p, *_ = copia
    assert p["validos"] + p["cuarentena"] == p["registros_bronce"]
    assert p["pct_cuarentena"] <= pipeline.MAX_PCT_CUARENTENA


def test_oro_tiene_serie_suficiente(copia):
    _, _, o, *_ = copia
    assert o["meses_completos"] >= pipeline.MIN_MESES


def test_oro_es_reproducible(copia):
    """El oro recalculado desde Bronce coincide con el publicado en el repositorio."""
    destino, *_ = copia
    nuevo = pd.read_csv(destino / "publicacion" / "observatorio_fiscal_mensual.csv")
    publicado = pd.read_csv(RAIZ / "publicacion" / "observatorio_fiscal_mensual.csv")
    columnas = ["mes", "fix_prom", "tiie_prom", "inpc", "inflacion_anual"]
    pd.testing.assert_frame_equal(nuevo[columnas], publicado[columnas])


def test_completitud_de_oro(copia):
    destino, *_ = copia
    df = pd.read_csv(destino / "publicacion" / "observatorio_fiscal_mensual.csv")
    assert df.notna().mean().mean() >= 0.95          # umbral del Sello TDL (ISO/IEC 25012)


def test_geo_sin_datos_personales(copia):
    destino, _, _, g, _ = copia
    assert g["entidades"] == 32
    den = pd.read_csv(destino / "datos" / "plata" / "geo_denue_contables.csv", nrows=5)
    for col in ("nom_estab", "raz_social", "telefono", "correoelec", "www"):
        assert col not in den.columns


def test_linaje_de_un_mes(copia):
    destino, *_ = copia
    r = linaje.rastrear("2024-06", destino)
    assert len(r) > 0
    assert r["archivo_bronce"].str.startswith("datos/bronce/").all()


def test_publicacion_valida(copia):
    *_, pub = copia
    assert pub["recursos"]


def test_pipeline_completo(copia, monkeypatch):
    destino, *_ = copia
    for mod, fn in ((plata, "ejecutar"), (oro, "ejecutar"), (publicar, "ejecutar")):
        orig = getattr(mod, fn)
        monkeypatch.setattr(mod, fn, lambda orig=orig: orig(destino))
    monkeypatch.setattr(geo, "ejecutar", lambda orig=geo.ejecutar: orig(destino, con_mapa=False))
    assert pipeline.principal() == 0
