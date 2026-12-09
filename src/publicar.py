"""Publicación del dataset curado (E3): Oro -> publicacion/

Genera, a partir de la capa Oro, el paquete que se entrega a terceros:

  publicacion/observatorio_fiscal_mensual.csv|.parquet       CC BY 4.0  (Banxico)
  publicacion/despachos_contables_municipios.csv|.parquet    CC BY 4.0  (INEGI, DENUE)
  publicacion/infraestructura_fiscal_entidades.csv|.parquet  ODbL 1.0   (deriva de OpenStreetMap)
  publicacion/datapackage.json   descripción estándar (Frictionless Data Package): esquema, licencias, fuentes
  publicacion/LICENCIA.md        qué licencia aplica a cada archivo y cómo citar
  publicacion/SHA256SUMS         hash de cada archivo para verificar la descarga

La ficha técnica completa está en docs/E3/datasheet.md.
"""
import hashlib
import json
import pathlib
import sys

import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
NOMBRE = "observatorio-contabilidad-cumplimiento-fiscal"

CC_BY = {"name": "CC-BY-4.0", "title": "Creative Commons Attribution 4.0", "path": "https://creativecommons.org/licenses/by/4.0/"}
ODBL = {"name": "ODbL-1.0", "title": "Open Data Commons Open Database License 1.0", "path": "https://opendatacommons.org/licenses/odbl/1-0/"}
F_BANXICO = {"title": "Banco de México, Sistema de Información Económica (SIE API)", "path": "https://www.banxico.org.mx/SieAPIRest/"}
F_DENUE = {"title": "INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE)", "path": "https://www.inegi.org.mx/app/descarga/"}
F_OSM = {"title": "© colaboradores de OpenStreetMap, vía Overpass API", "path": "https://www.openstreetmap.org/copyright"}
F_GEOB = {"title": "geoBoundaries gbOpen MEX ADM1 (límites del INEGI)", "path": "https://www.geoboundaries.org/"}

LIN = {"fecha_ingesta": ("string", "Fecha y hora UTC (ISO 8601) de la captura de Bronce más reciente usada"),
       "archivos_bronce": ("string", "Archivos de Bronce que formaron el registro, separados por ';' (ver repositorio)")}

TABLAS = {
    "observatorio_fiscal_mensual": {
        "origen": "datos/oro/integrado_mensual.csv", "licencia": CC_BY, "fuentes": [F_BANXICO],
        "titulo": "Indicadores mensuales para el trabajo contable: tipo de cambio, TIIE, INPC e inflación",
        "clave": ["mes"],
        "campos": {
            "mes": ("string", "Mes en formato AAAA-MM"),
            "fix_prom": ("number", "Tipo de cambio FIX promedio del mes (pesos por dólar)"),
            "fix_cierre": ("number", "Tipo de cambio FIX del último día hábil del mes"),
            "fix_std": ("number", "Desviación estándar diaria del FIX en el mes"),
            "fix_var_mensual": ("number", "Variación porcentual del FIX promedio contra el mes anterior"),
            "tiie_prom": ("number", "TIIE a 28 días promedio del mes (%)"),
            "udis_prom": ("number", "Valor promedio de la UDI en el mes (pesos)"),
            "inpc": ("number", "Índice Nacional de Precios al Consumidor (base 2Q jul 2018 = 100)"),
            "inflacion_anual": ("number", "Variación porcentual del INPC contra el mismo mes del año anterior"),
            "tasa_real": ("number", "TIIE promedio menos inflación anual (puntos porcentuales)"),
            "dias_fix_imputados": ("integer", "Días hábiles sin FIX publicado que se completaron por interpolación"),
            **LIN},
    },
    "despachos_contables_municipios": {
        "origen": "datos/oro/geo_municipios.csv", "licencia": CC_BY, "fuentes": [F_DENUE],
        "titulo": "Establecimientos de contabilidad (SCIAN 541211 y 541219) por municipio",
        "clave": ["cve_geo"],
        "campos": {
            "cve_geo": ("string", "Clave geoestadística del municipio (entidad + municipio, 5 dígitos)"),
            "cve_ent": ("string", "Clave de la entidad (2 dígitos)"),
            "entidad": ("string", "Nombre de la entidad"),
            "cve_mun": ("string", "Clave del municipio (3 dígitos)"),
            "municipio": ("string", "Nombre del municipio"),
            "denue_contables": ("integer", "Establecimientos de contabilidad registrados en el DENUE"),
            "denue_contables_11_o_mas": ("integer", "De ellos, con 11 o más personas ocupadas"),
            "fecha_ingesta": LIN["fecha_ingesta"],
            "archivo_bronce": ("string", "Zip del DENUE del que salió el conteo")},
    },
    "infraestructura_fiscal_entidades": {
        "origen": "datos/oro/geo_entidades.csv", "licencia": ODBL, "fuentes": [F_OSM, F_DENUE, F_GEOB],
        "titulo": "Infraestructura contable y fiscal por entidad federativa (OSM y DENUE)",
        "clave": ["clave_iso"],
        "campos": {
            "clave_iso": ("string", "Clave ISO 3166-2 de la entidad"),
            "entidad": ("string", "Nombre de la entidad"),
            "area_km2": ("number", "Área en km² (EPSG:6372)"),
            "denue_contables": ("integer", "Establecimientos de contabilidad en el DENUE"),
            "denue_contables_11_o_mas": ("integer", "De ellos, con 11 o más personas ocupadas"),
            "denue_por_1000km2": ("number", "Establecimientos de contabilidad por 1,000 km²"),
            "pct_nacional_denue": ("number", "Porcentaje nacional de establecimientos de contabilidad"),
            "despacho_contable": ("integer", "Despachos contables en OpenStreetMap"),
            "asesor_fiscal": ("integer", "Asesores fiscales en OpenStreetMap"),
            "oficina_sat": ("integer", "Oficinas del SAT en OpenStreetMap"),
            "recaudacion_local": ("integer", "Oficinas recaudadoras estatales o municipales en OpenStreetMap"),
            "banco": ("integer", "Sucursales bancarias en OpenStreetMap"),
            "bancos_por_1000km2": ("number", "Sucursales bancarias por 1,000 km²"),
            "cobertura_osm_pct": ("number", "Despachos y asesores de OSM como porcentaje de los del DENUE"),
            "fecha_ingesta": LIN["fecha_ingesta"]},
    },
}


def _tabla(raiz, nombre, spec) -> pd.DataFrame | None:
    ruta = raiz / spec["origen"]
    if not ruta.exists():
        return None
    texto = {c for c, (t, _) in spec["campos"].items() if t == "string"}
    df = pd.read_csv(ruta, dtype={c: str for c in texto})
    if nombre == "observatorio_fiscal_mensual":   # sólo meses completos y dentro del contrato de Oro
        df = df[df["mes_completo"] & df["motivo_contrato"].fillna("").eq("")]
        df = df.rename(columns={"fix_dias_imputados": "dias_fix_imputados"})
    cols = [c for c in spec["campos"] if c in df.columns]
    df = df[cols].copy()
    for c, (t, _) in spec["campos"].items():
        if c in df and t == "integer":
            df[c] = df[c].astype("Int64")
        elif c in df and t == "number":
            df[c] = df[c].astype(float).round(6)
    return df.sort_values(spec["clave"]).reset_index(drop=True)


def validar(df: pd.DataFrame, spec) -> list[str]:
    """Contrato de publicación: clave única y sin nulos, y nada fuera del esquema documentado."""
    errores = []
    if df[spec["clave"]].isna().any().any() or df.duplicated(spec["clave"]).any():
        errores.append(f"clave {spec['clave']} con nulos o duplicados")
    extra = set(df.columns) - set(spec["campos"])
    if extra:
        errores.append(f"columnas sin documentar: {sorted(extra)}")
    return errores


def ejecutar(raiz=RAIZ) -> dict:
    dest = raiz / "publicacion"
    dest.mkdir(exist_ok=True)
    recursos, hashes, errores = [], {}, {}
    for nombre, spec in TABLAS.items():
        df = _tabla(raiz, nombre, spec)
        if df is None:
            print(f"AVISO publicar: falta {spec['origen']}; {nombre} no se publica en esta corrida", file=sys.stderr)
            continue
        if e := validar(df, spec):
            errores[nombre] = e
            continue
        df.to_csv(dest / f"{nombre}.csv", index=False, encoding="utf-8", lineterminator="\n")
        df.to_parquet(dest / f"{nombre}.parquet", index=False)
        recursos.append({
            "name": nombre, "title": spec["titulo"], "path": f"{nombre}.csv", "format": "csv", "mediatype": "text/csv",
            "encoding": "utf-8", "licenses": [spec["licencia"]], "sources": spec["fuentes"],
            "schema": {"fields": [{"name": c, "type": spec["campos"][c][0], "description": spec["campos"][c][1]}
                                  for c in df.columns], "primaryKey": spec["clave"]},
            "filas": int(len(df)),
        })
    if errores:
        raise ValueError(f"el dataset no cumple el contrato de publicación: {errores}")
    meses = pd.read_csv(dest / "observatorio_fiscal_mensual.csv", usecols=["mes"])["mes"] \
        if (dest / "observatorio_fiscal_mensual.csv").exists() else pd.Series(dtype=str)
    paquete = {
        "name": NOMBRE, "version": VERSION,
        "title": "Observatorio Contabilidad y Cumplimiento Fiscal: dataset curado",
        "description": "Indicadores macroeconómicos mensuales que usa el trabajo contable (Banxico) e infraestructura "
                       "contable y fiscal por entidad y municipio (DENUE del INEGI y OpenStreetMap). Ficha técnica: "
                       "docs/E3/datasheet.md del repositorio.",
        "homepage": "https://github.com/ElPvP1x/ProyectoFinal",
        "contributors": [{"title": "Cristopher Amaro Granero", "role": "author"},
                         {"title": "Yerik Monroy García", "role": "author"}],
        "licenses": [CC_BY, ODBL],
        "temporal": {"inicio": str(meses.min()) if len(meses) else None, "fin": str(meses.max()) if len(meses) else None},
        "keywords": ["contabilidad", "SAT", "tipo de cambio", "inflación", "DENUE", "México"],
        "resources": recursos,
    }
    (dest / "datapackage.json").write_text(json.dumps(paquete, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8", newline="\n")
    for f in sorted(dest.iterdir()):
        if f.suffix in (".csv", ".parquet", ".json"):
            hashes[f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    (dest / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in hashes.items()), encoding="utf-8", newline="\n")
    return {"version": VERSION, "recursos": {r["name"]: r["filas"] for r in recursos}}


if __name__ == "__main__":
    print(json.dumps(ejecutar(), indent=2, ensure_ascii=False))
