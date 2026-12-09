"""Reducción de errores (E3): se inyectan fallas en Bronce y se compara cómo reacciona cada versión.

Cada escenario parte de la misma copia de Bronce y agrega UNA captura defectuosa (más nueva que
las demás y registrada en el manifiesto, como si la fuente la hubiera entregado así), salvo el
escenario de archivo alterado, que modifica una captura existente sin tocar el manifiesto.

Resultado de cada corrida:
  caida               el pipeline termina con un error de Python no controlado: esa semana no hay datos
  silenciosa          termina bien pero Oro cambió sin ningún aviso: el error llega a los usuarios
  detenida_con_motivo se detiene a propósito con un mensaje claro (lo correcto ante un archivo alterado)
  contenida           termina bien y el defecto no llega a Oro, o llega señalado (aviso, cuarentena o
                      mes fuera del contrato de Oro)

La línea base de Bronce usa el DENUE con columnas en minúsculas, como lo publicaba el INEGI hasta
mayo de 2026, para que "antes" (tag e2) tenga una corrida limpia con qué compararse.

Uso: python bench/inyeccion_fallas.py --datos <raiz con datos/bronce y una captura del DENUE>
Resultado: docs/E3/inyeccion_fallas.csv
"""
import argparse
import hashlib
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parents[1]
NUEVA = "20261201T000000Z"          # posterior a todas las capturas reales
ORO_CLAVE = ["fix_prom", "fix_cierre", "tiie_prom", "udis_prom", "inpc", "inflacion_anual", "tasa_real"]


def _ultima(raiz, fuente, serie, patron="*.json"):
    return sorted((raiz / "datos" / "bronce" / fuente / serie).glob(patron))[-1]


def agregar(raiz, fuente, serie, contenido: bytes, ext="json"):
    """Nueva captura registrada en el manifiesto, igual que la guardaría el extractor."""
    ruta = raiz / "datos" / "bronce" / fuente / serie / f"{NUEVA}.{ext}"
    ruta.write_bytes(contenido)
    with open(raiz / "datos" / "bronce" / "manifiesto.csv", "a", encoding="utf-8", newline="\n") as f:
        f.write(f"{NUEVA},{fuente},{serie},{ruta.name},{len(contenido)},{hashlib.sha256(contenido).hexdigest()}\n")


def zip_con_encabezado(origen: pathlib.Path, transformar) -> bytes:
    """Copia el zip del DENUE cambiando sólo la primera línea (encabezado) del CSV."""
    buf = io.BytesIO()
    with zipfile.ZipFile(origen) as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            datos = zin.read(i.filename)
            if i.filename.startswith("conjunto_de_datos/") and i.filename.endswith(".csv"):
                enc, resto = datos.split(b"\n", 1)
                datos = transformar(enc.decode("latin-1")).encode("latin-1") + b"\n" + resto
            zout.writestr(i, datos)
    return buf.getvalue()


def _banxico(raiz, serie, mod):
    d = json.loads(_ultima(raiz, "banxico_sie", serie).read_text(encoding="utf-8"))
    mod(d["bmx"]["series"][0]["datos"])
    agregar(raiz, "banxico_sie", serie, json.dumps(d).encode())


def _inpc_mal(datos):
    for o in datos:
        if o["fecha"] == "01/06/2024":
            o["dato"] = f"{float(o['dato']) * 1.5:.3f}"      # sigue dentro del rango 50-300


ESCENARIOS = {
    "denue_columnas_en_mayusculas (cambio real del INEGI, 20-nov-2026)":
        lambda r, z: agregar(r, "inegi_denue", "denue_sector54", zip_con_encabezado(z, str.upper), "zip"),
    "denue_sin_columna_latitud":
        lambda r, z: agregar(r, "inegi_denue", "denue_sector54",
                             zip_con_encabezado(z, lambda e: e.replace('"latitud"', '"lat_aprox"')), "zip"),
    "denue_zip_incompleto (descarga cortada)":
        lambda r, z: agregar(r, "inegi_denue", "denue_sector54", z.read_bytes()[:1_000_000], "zip"),
    "banxico_json_cortado":
        lambda r, z: agregar(r, "banxico_sie", "tipo_cambio_fix_usd_mxn_diario",
                             _ultima(r, "banxico_sie", "tipo_cambio_fix_usd_mxn_diario").read_bytes()[:50_000]),
    "banxico_serie_sin_datos":
        lambda r, z: _banxico(r, "tiie_28_dias_diaria", lambda d: d.clear()),
    "banxico_respuesta_de_error (token vencido)":
        lambda r, z: agregar(r, "banxico_sie", "valor_udis_diario",
                             json.dumps({"error": {"mensaje": "Token inválido", "detalle": "401"}}).encode()),
    "overpass_sin_elementos (timeout del servidor)":
        lambda r, z: agregar(r, "osm_overpass", "infraestructura_contable_mx",
                             json.dumps({"version": 0.6, "elements": [], "remark": "runtime error: Query timed out"}).encode()),
    "geoboundaries_con_31_entidades":
        lambda r, z: agregar(r, "geoboundaries", "entidades_mx_adm1", _sin_una_entidad(r)),
    "inpc_mal_capturado_dentro_de_rango (jun-2024 x1.5)":
        lambda r, z: _banxico(r, "inpc_general_mensual", _inpc_mal),
    "banxico_valores_no_disponibles (N/E)":
        lambda r, z: _banxico(r, "tipo_cambio_fix_usd_mxn_diario",
                              lambda d: [o.update(dato="N/E") for o in d[-15:]]),
    "banxico_registros_duplicados":
        lambda r, z: _banxico(r, "tipo_cambio_fix_usd_mxn_diario", lambda d: d.extend(d[-20:])),
    "bronce_alterado_despues_de_capturar":
        lambda r, z: _alterar(r),
}


def _sin_una_entidad(r) -> bytes:
    g = json.loads(_ultima(r, "geoboundaries", "entidades_mx_adm1").read_text(encoding="utf-8"))
    g["features"] = g["features"][:-1]
    return json.dumps(g).encode()


def _alterar(r):
    ruta = _ultima(r, "banxico_sie", "tipo_cambio_fix_usd_mxn_diario")
    ruta.write_bytes(ruta.read_bytes().replace(b'"dato":"1', b'"dato":"2', 1))   # sin tocar el manifiesto


def base(datos: pathlib.Path, destino: pathlib.Path) -> pathlib.Path:
    """Bronce de referencia: copia real, con el DENUE en el formato anterior (encabezado en minúsculas)."""
    shutil.copytree(datos / "datos" / "bronce", destino / "datos" / "bronce")
    z = _ultima(destino, "inegi_denue", "denue_sector54", "*.zip")
    nuevo = zip_con_encabezado(z, str.lower)
    man = destino / "datos" / "bronce" / "manifiesto.csv"
    lineas = [l for l in man.read_text(encoding="utf-8").splitlines() if z.name not in l]
    z.write_bytes(nuevo)
    lineas.append(f"{z.stem},inegi_denue,denue_sector54,{z.name},{len(nuevo)},{hashlib.sha256(nuevo).hexdigest()}")
    man.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    return z


def codigo(version, ref, destino):
    if version == "antes":
        tar = subprocess.run(["git", "archive", ref, "src", "config"], cwd=RAIZ, capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(destino, filter="data")
    else:
        shutil.copytree(RAIZ / "src", destino / "src", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(RAIZ / "config", destino / "config")
    (destino / "docs" / "E2").mkdir(parents=True, exist_ok=True)


def correr(raiz) -> tuple[int, str]:
    import os
    r = subprocess.run([sys.executable, "src/pipeline.py"], cwd=raiz, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900, env=os.environ | {"PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def salidas(raiz) -> dict:
    out = {}
    oro = raiz / "datos" / "oro" / "integrado_mensual.csv"      # meses completos, todas las series
    if oro.exists():
        d = pd.read_csv(oro, index_col="mes")
        out["oro"] = d[d["mes_completo"]].reindex(columns=ORO_CLAVE).round(6)
    ent = raiz / "datos" / "oro" / "geo_entidades.csv"
    if ent.exists():
        e = pd.read_csv(ent)
        out["geo"] = e[[c for c in e.columns if c in ("entidad", "banco", "despacho_contable", "oficina_sat", "denue_contables")]]
    return out


def iguales(a: dict, b: dict) -> bool:
    return a.keys() == b.keys() and all(a[k].shape == b[k].shape and a[k].equals(b[k]) for k in a)


def clasificar(codigo_salida, texto, s, ref) -> str:
    if codigo_salida != 0:
        if "Traceback" in texto and "manifiesto" not in texto and "cambio despues" not in texto:
            return "caida"
        return "detenida_con_motivo"
    if iguales(s, ref):
        return "contenida"
    # la cuarentena de la puerta de calidad (E1) también cuenta como señalar el defecto
    señalado = re.search(r"AVISO|fuera del contrato|captura descartada|cuarentena por", texto)
    return "contenida" if señalado else "silenciosa"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", type=pathlib.Path, default=RAIZ)
    ap.add_argument("--antes", default="e2")
    a = ap.parse_args()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="fallas_"))
    zbase = base(a.datos.resolve(), tmp / "base")
    from concurrent.futures import ThreadPoolExecutor
    refs = {}
    for version in ("antes", "despues"):
        ref_raiz = tmp / f"{version}_referencia"
        shutil.copytree(tmp / "base", ref_raiz)
        codigo(version, a.antes, ref_raiz)
        c, texto = correr(ref_raiz)
        if c:
            raise RuntimeError(f"la corrida limpia de {version} falló:\n{texto[-1500:]}")
        refs[version] = salidas(ref_raiz)

    def uno(trabajo):
        version, i, nombre, aplicar = trabajo
        r = tmp / f"{version}_{i:02d}"
        shutil.copytree(tmp / "base", r)
        codigo(version, a.antes, r)
        aplicar(r, r / zbase.relative_to(tmp / "base"))
        c, texto = correr(r)
        res = clasificar(c, texto, salidas(r), refs[version])
        ultima = [l for l in texto.strip().splitlines() if l.strip()][-1][:160] if texto.strip() else ""
        print(f"{version:8} {res:20} {nombre}", flush=True)
        shutil.rmtree(r, ignore_errors=True)
        return {"escenario": nombre, "version": version, "resultado": res, "codigo_salida": c, "ultima_linea": ultima}

    trabajos = [(v, i, n, f) for v in ("antes", "despues") for i, (n, f) in enumerate(ESCENARIOS.items(), 1)]
    with ThreadPoolExecutor(max_workers=4) as ex:      # cada corrida es un proceso aparte en su propia carpeta
        filas = list(ex.map(uno, trabajos))
    df = pd.DataFrame(filas)
    (RAIZ / "docs" / "E3").mkdir(parents=True, exist_ok=True)
    df.to_csv(RAIZ / "docs" / "E3" / "inyeccion_fallas.csv", index=False, encoding="utf-8")
    print(pd.crosstab(df["resultado"], df["version"]))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
