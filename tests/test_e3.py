"""Pruebas de E3: respaldo de capturas, contratos, procesamiento incremental y publicación. Lotes DE PRUEBA."""
import hashlib
import json
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd
import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import capturas  # noqa: E402
import denue
import geo
import incremental
import linaje
import oro
import plata
import publicar
from capturas import ErrorContrato  # noqa: E402


def _captura(raiz, fuente, serie, nombre, contenido: bytes, registrar=True):
    d = raiz / "datos" / "bronce" / fuente / serie
    d.mkdir(parents=True, exist_ok=True)
    (d / nombre).write_bytes(contenido)
    if registrar:
        with open(raiz / "datos" / "bronce" / "manifiesto.csv", "a", encoding="utf-8") as f:
            f.write(f"{pathlib.Path(nombre).stem},{fuente},{serie},{nombre},{len(contenido)},"
                    f"{hashlib.sha256(contenido).hexdigest()}\n")
    return d / nombre


def _banxico(fechas_valores):
    return json.dumps({"bmx": {"series": [{"datos": [{"fecha": f, "dato": v} for f, v in fechas_valores]}]}}).encode()


BUENA = _banxico([("02/01/2025", "20.5"), ("03/01/2025", "20.6")])


def test_captura_danada_usa_la_anterior(tmp_path):
    _captura(tmp_path, "banxico_sie", "serie_x", "20260101T000000Z.json", BUENA)
    _captura(tmp_path, "banxico_sie", "serie_x", "20260108T000000Z.json", BUENA[:30])      # JSON cortado
    ficha, df, descartadas = capturas.elegir(tmp_path, "banxico_sie", "serie_x", plata.parsear)
    assert ficha["archivo_bronce"].endswith("20260101T000000Z.json")
    assert len(df) == 2 and len(descartadas) == 1 and "JSONDecodeError" in descartadas[0]["motivo"]


def test_respuesta_de_error_de_la_api_no_pasa(tmp_path):
    _captura(tmp_path, "banxico_sie", "serie_x", "20260101T000000Z.json", BUENA)
    _captura(tmp_path, "banxico_sie", "serie_x", "20260108T000000Z.json", b'{"error": {"mensaje": "Token invalido"}}')
    _captura(tmp_path, "banxico_sie", "serie_x", "20260115T000000Z.json", _banxico([]))     # sin observaciones
    ficha, _, descartadas = capturas.elegir(tmp_path, "banxico_sie", "serie_x", plata.parsear)
    assert ficha["archivo_bronce"].endswith("20260101T000000Z.json") and len(descartadas) == 2


def test_archivo_alterado_detiene_aunque_haya_respaldo(tmp_path):
    _captura(tmp_path, "banxico_sie", "serie_x", "20260101T000000Z.json", BUENA)
    ruta = _captura(tmp_path, "banxico_sie", "serie_x", "20260108T000000Z.json", BUENA)
    ruta.write_bytes(BUENA.replace(b"20.6", b"99.9"))
    with pytest.raises(linaje.ErrorIntegridad):
        capturas.elegir(tmp_path, "banxico_sie", "serie_x", plata.parsear)


def _zip_denue(tmp_path, encabezado):
    filas = ['"1","541211","0 a 5 personas","06","Colima","002","Colima","19.24","-103.72","2019-11","JUAN PEREZ"',
             '"2","541110","0 a 5 personas","06","Colima","002","Colima","19.25","-103.73","2020-01","ABOGADOS"']
    ruta = tmp_path / "denue.zip"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("conjunto_de_datos/denue_inegi_54_.csv", (encabezado + "\n" + "\n".join(filas) + "\n").encode("latin-1"))
    return ruta


ENCABEZADO = '"id","codigo_act","per_ocu","cve_ent","entidad","cve_mun","municipio","latitud","longitud","fecha_alta","nom_estab"'


def test_denue_acepta_columnas_en_mayusculas(tmp_path):
    df = denue.leer_csv(_zip_denue(tmp_path, ENCABEZADO.upper()))     # formato del 20-nov-2026
    assert list(df.columns) == denue.CAMPOS and len(df) == 1 and "nom_estab" not in df.columns


def test_denue_sin_columna_es_error_de_contrato(tmp_path):
    with pytest.raises(ErrorContrato, match="latitud"):
        denue.leer_csv(_zip_denue(tmp_path, ENCABEZADO.replace('"latitud"', '"lat_aprox"')))


def test_geoboundaries_incompleto_es_error_de_contrato(tmp_path):
    feats = [{"type": "Feature", "properties": {"shapeName": f"E{i}", "shapeISO": f"MX-{i:02d}"},
              "geometry": {"type": "Polygon", "coordinates": [[[i, 0], [i + 1, 0], [i + 1, 1], [i, 0]]]}} for i in range(31)]
    ruta = tmp_path / "gb.json"
    ruta.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    with pytest.raises(ErrorContrato, match="32"):
        geo.leer_entidades(ruta)


def test_contrato_de_oro_detecta_inpc_mal_capturado():
    meses = pd.period_range("2023-01", periods=30, freq="M")
    inpc = pd.Series(np.linspace(128, 140, 30), index=meses)
    inpc.iloc[17] *= 1.5                                            # sigue dentro de 50-300
    df = pd.DataFrame({"fix_prom": 18.0, "tiie_prom": 11.0, "inpc": inpc}, index=meses)
    df["fix_var_mensual"] = df["fix_prom"].pct_change() * 100
    df["inflacion_anual"] = df["inpc"].pct_change(12) * 100
    motivo = oro.contrato(df)
    assert motivo.iloc[17] != "" and motivo.iloc[:12].eq("").all()   # el mes malo sí, los meses sanos no
    assert "inflacion_anual_implausible" in motivo.iloc[17]


def test_incremental_detecta_cambio_de_insumo(tmp_path):
    salida = tmp_path / "x.csv"
    salida.write_text("a\n")
    h1 = incremental.huella(["aaa"], ["oro.py"])
    incremental.guardar(tmp_path, "etapa", h1)
    assert incremental.vigente(tmp_path, "etapa", h1, [salida])
    assert not incremental.vigente(tmp_path, "etapa", incremental.huella(["bbb"], ["oro.py"]), [salida])
    salida.unlink()
    assert not incremental.vigente(tmp_path, "etapa", h1, [salida])   # sin salidas no se reutiliza


def test_contrato_de_publicacion():
    spec = publicar.TABLAS["observatorio_fiscal_mensual"]
    df = pd.DataFrame({"mes": ["2024-01", "2024-01"], "fix_prom": [17.0, 17.1]})
    assert any("duplicados" in e for e in publicar.validar(df, spec))
    assert any("sin documentar" in e for e in publicar.validar(df.assign(otra=1).iloc[:1], spec))


PUB = RAIZ / "publicacion"


@pytest.mark.skipif(not (PUB / "datapackage.json").exists(), reason="correr src/pipeline.py primero")
def test_dataset_publicado_coincide_con_su_descripcion():
    paquete = json.loads((PUB / "datapackage.json").read_text(encoding="utf-8"))
    sumas = dict(reversed(l.split("  ")) for l in (PUB / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
    for r in paquete["resources"]:
        df = pd.read_csv(PUB / r["path"])
        assert list(df.columns) == [f["name"] for f in r["schema"]["fields"]]
        assert len(df) == r["filas"] and r["licenses"]
        assert pd.read_parquet(PUB / r["path"].replace(".csv", ".parquet")).shape == df.shape
        assert hashlib.sha256((PUB / r["path"]).read_bytes()).hexdigest() == sumas[r["path"]]
    for campo in denue.PERSONALES:   # cero datos personales en lo publicado
        assert all(campo not in [f["name"] for f in r["schema"]["fields"]] for r in paquete["resources"])
