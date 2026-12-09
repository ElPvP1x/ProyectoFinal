"""Mediciones para las evaluaciones ISO/IEC 25012 (datos), ISO/IEC 25010 (producto) y la retrospectiva PSP.

Todo se mide sobre archivos del repositorio; ningún número de los documentos de calidad se escribe a mano.

Uso:   python calidad/evaluar.py
Salida: calidad/evaluacion.json
"""
import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys

import numpy as np
import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PUB = RAIZ / "publicacion"
PERSONALES = ["nom_estab", "raz_social", "telefono", "correoelec", "www", "nom_vial", "numero_ext", "rfc", "nombre"]


def existe(v) -> bool:
    return bool(v) and all((RAIZ / a).exists() for a in str(v).split(";"))


def iso25012() -> dict:
    paquete = json.loads((PUB / "datapackage.json").read_text(encoding="utf-8"))
    man = pd.read_csv(RAIZ / "datos" / "bronce" / "manifiesto.csv", header=None,
                      names=["captura", "fuente", "serie", "archivo", "bytes", "sha256"])
    sumas = dict(reversed(x.split("  ")) for x in (PUB / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if x.strip())
    r = {"recursos": {}}
    tipos = {"number": "float64", "integer": "int64"}
    for res in paquete["resources"]:
        df = pd.read_csv(PUB / res["path"])
        campos = res["schema"]["fields"]
        conformes, total = 0, 0
        for f in campos:
            s = df[f["name"]]
            ok = s.notna()
            if f["type"] in tipos:
                ok &= pd.to_numeric(s, errors="coerce").notna()
            c = f.get("constraints", {})
            if "minimum" in c:
                ok &= pd.to_numeric(s, errors="coerce") >= c["minimum"]
            if "maximum" in c:
                ok &= pd.to_numeric(s, errors="coerce") <= c["maximum"]
            conformes += int(ok.sum()); total += int(s.notna().sum())
        pk = res["schema"].get("primaryKey")
        pk = [pk] if isinstance(pk, str) else pk
        if "archivos_bronce" in df or "archivo_bronce" in df:
            rastreables = df["archivos_bronce" if "archivos_bronce" in df else "archivo_bronce"].fillna("").apply(existe)
        else:   # la tabla publicada por entidad se rastrea por su versión en oro, que conserva sus archivos de bronce
            oro = pd.read_csv(RAIZ / "datos" / "oro" / "geo_entidades.csv")
            cols = [c for c in oro.columns if c.startswith("archivo_bronce")]
            rastreables = oro[cols].fillna("").apply(lambda f: all(existe(v) for v in f), axis=1)
        r["recursos"][res["name"]] = {
            "filas": int(len(df)), "columnas": int(df.shape[1]),
            "completitud_pct": round(100 * df.notna().to_numpy().mean(), 2),
            "exactitud_sintactica_pct": round(100 * conformes / total, 2) if total else None,
            "unicidad_llave_pct": round(100 * (1 - df.duplicated(pk).mean()), 2),
            "trazabilidad_pct": round(100 * rastreables.mean(), 2),
            "comprensibilidad_pct": round(100 * np.mean([bool(f.get("description")) for f in campos]), 1),
            "integridad_archivo": sumas.get(res["path"]) == hashlib.sha256((PUB / res["path"]).read_bytes()).hexdigest(),
            "columnas_personales": [c for c in df.columns if c.lower() in PERSONALES],
            "dias_desde_captura": int((pd.Timestamp.now(tz="UTC") - pd.to_datetime(df["fecha_ingesta"]).max()).days),
        }
    m = pd.read_csv(PUB / "observatorio_fiscal_mensual.csv")
    # Exactitud semántica: la inflación publicada se recalcula desde el INPC publicado
    infl = (m["inpc"] / m["inpc"].shift(12) - 1) * 100
    d = (infl - m["inflacion_anual"]).abs().dropna()
    # Consistencia entre columnas: tasa real = TIIE - inflación (la definición del diccionario)
    tr = (m["tiie_prom"] - m["inflacion_anual"] - m["tasa_real"]).abs()
    tr2 = (((1 + m["tiie_prom"] / 100) / (1 + m["inflacion_anual"] / 100) - 1) * 100 - m["tasa_real"]).abs()
    # Consistencia con la fuente: el promedio mensual del FIX se recalcula desde Plata (datos diarios)
    fix = pd.read_csv(RAIZ / "datos" / "plata" / "tipo_cambio_fix_usd_mxn_diario.csv")
    fix["mes"] = pd.to_datetime(fix["fecha"]).dt.to_period("M").astype(str)
    prom = fix.groupby("mes")["valor_limpio"].mean()          # oro promedia la serie limpia (con días imputados)
    dfix = (m.set_index("mes")["fix_prom"] - prom.reindex(m["mes"]).values).abs()
    crudo = (m.set_index("mes")["fix_prom"] - fix.groupby("mes")["valor"].mean().reindex(m["mes"]).values).abs()
    ultimo = pd.Period(m["mes"].max(), "M")
    r["observatorio_fiscal_mensual"] = {
        "exactitud_semantica_inflacion_pct": round(100 * (d < 0.01).mean(), 2), "max_dif_inflacion_pp": round(float(d.max()), 5),
        "consistencia_tasa_real_pct": round(100 * max((tr < 0.01).mean(), (tr2 < 0.01).mean()), 2),
        "consistencia_fix_con_plata_pct": round(100 * (dfix < 1e-4).mean(), 2), "max_dif_fix": round(float(dfix.max()), 6),
        "efecto_imputacion_max_mxn": round(float(crudo.max()), 4), "meses_afectados_por_imputacion": int((crudo > 1e-4).sum()),
        "dias_fix_imputados": int(m["dias_fix_imputados"].sum()),
        "ultimo_mes_publicado": str(ultimo),
        "rezago_dias_ultimo_mes": int((pd.Timestamp.now() - ultimo.end_time).days),
        "credibilidad_fuente_oficial_pct": 100.0 if m["archivos_bronce"].str.contains("banxico_sie").all() else None,
        "archivos_bronce_en_manifiesto_pct": round(100 * m["archivos_bronce"].str.split(";").explode().map(
            lambda a: pathlib.Path(a).name in set(man["archivo"])).mean(), 2),
    }
    tam = {p.name: round(p.stat().st_size / 1024, 1) for p in PUB.iterdir() if p.suffix in (".csv", ".parquet")}
    r["eficiencia_kb"] = tam
    r["formatos_abiertos"] = sorted({p.suffix for p in PUB.iterdir() if p.is_file()})
    return r


def complejidad() -> dict:
    """Complejidad ciclomática aproximada por función (ramas + 1), como la mide radon."""
    nodos = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp, ast.IfExp, ast.comprehension, ast.ExceptHandler)
    fs = []
    for p in (RAIZ / "src").glob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.FunctionDef):
                fs.append((f"{p.stem}.{n.name}", 1 + sum(isinstance(x, nodos) for x in ast.walk(n))))
    v = np.array([c for _, c in fs])
    return {"funciones": len(fs), "cc_media": round(float(v.mean()), 2), "cc_max": int(v.max()),
            "funcion_cc_max": max(fs, key=lambda x: x[1])[0], "pct_cc_menor_o_igual_10": round(100 * (v <= 10).mean(), 1)}


def psp() -> dict:
    out = {}
    for p in sorted((RAIZ / "calidad").glob("tiempo-*.csv")):
        quien = p.stem.split("-", 1)[1]
        t = pd.read_csv(p)
        dfc = pd.read_csv(RAIZ / "calidad" / f"defectos-{quien}.csv")
        if t.empty:
            out[quien] = {"registros_tiempo": 0, "registros_defectos": int(len(dfc))}
            continue
        t["entrega"] = t["actividad"].str.extract(r"^(E\d)")
        dfc["entrega"] = dfc["id"].str.extract(r"^(E\d)")
        minutos = t.groupby("entrega")["minutos_netos"].sum().to_dict()
        fase_t = t.groupby("fase")["minutos_netos"].sum().to_dict()
        iny = dfc.groupby("fase_origen").size().to_dict(); elim = dfc.groupby("fase_detectado").size().to_dict()
        rev = dfc["fase_detectado"].eq("Revision").sum(); prue = dfc["fase_detectado"].eq("Pruebas").sum()
        out[quien] = {
            "registros_tiempo": int(len(t)), "registros_defectos": int(len(dfc)),
            "minutos_por_entrega": {k: int(v) for k, v in minutos.items()},
            "defectos_por_entrega": dfc.groupby("entrega").size().to_dict(),
            "minutos_por_fase": {k: int(v) for k, v in fase_t.items()},
            "defectos_inyectados_por_fase": iny, "defectos_eliminados_por_fase": elim,
            "defectos_por_tipo": dfc.groupby("tipo").size().to_dict(),
            "minutos_correccion_total": int(dfc["min_correccion"].sum()),
            "minutos_correccion_medio": round(float(dfc["min_correccion"].mean()), 1),
            "defectos_por_hora_revision": round(rev / (fase_t.get("Revision", 0) / 60), 2) if fase_t.get("Revision") else None,
            "pct_eliminados_antes_de_pruebas": round(100 * rev / len(dfc), 1),
            "eliminados_en_pruebas": int(prue),
            "tiene_estimaciones": any(re.search("estim", c) for c in t.columns),
        }
    return out


def main():
    r = {"iso25012": iso25012(), "complejidad": complejidad(), "psp": psp()}
    try:
        lineas = subprocess.run([sys.executable, "-m", "pytest", "-q", "--co", "tests"], capture_output=True, text=True, cwd=RAIZ).stdout
        r["pruebas"] = int(re.search(r"(\d+) tests? collected", lineas).group(1))
    except Exception:
        r["pruebas"] = None
    (RAIZ / "calidad" / "evaluacion.json").write_text(json.dumps(r, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
