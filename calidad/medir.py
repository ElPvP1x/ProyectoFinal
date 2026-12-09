"""Mide la fiabilidad de la captura y los objetivos de calidad del E0 con datos reales.

1. Bitácora de ejecuciones: baja de la API de GitHub cada intento (run_attempt) del workflow de
   captura y lo guarda en calidad/bitacora_capturas.csv. Un intento fallido es una falla; el
   tiempo de reparación va del inicio del intento fallido al final del siguiente intento exitoso.
2. Fiabilidad: tasa de éxito por ejecución, MTBF, MTTR y disponibilidad A = MTBF / (MTBF + MTTR),
   para todo el periodo y para los últimos 14 días (umbral del Sello TDL: 95 %).
3. Objetivos de calidad de docs/E0/ENTREGA.md: corridas exitosas, cobertura del manifiesto SHA-256
   y densidad de defectos (defectos por cada 100 líneas de código).

Uso:  python calidad/medir.py            (repositorio público: no necesita token; usa GITHUB_TOKEN si existe)
Salida: calidad/bitacora_capturas.csv y calidad/metricas.json
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys

import pandas as pd
import requests

RAIZ = pathlib.Path(__file__).resolve().parents[1]
REPO = os.environ.get("GITHUB_REPOSITORY", "ElPvP1x/ProyectoFinal")
WORKFLOW = "captura.yml"
API = "https://api.github.com"


def _get(url, **params):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "tdl-calidad"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    r = requests.get(url, headers=h, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def bitacora() -> pd.DataFrame:
    runs = _get(f"{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs", per_page=100)["workflow_runs"]
    filas = []
    for run in runs:
        for a in range(1, run["run_attempt"] + 1):
            x = run if a == run["run_attempt"] else _get(f"{API}/repos/{REPO}/actions/runs/{run['id']}/attempts/{a}")
            if x["status"] != "completed":
                continue
            filas.append({"run_id": run["id"], "intento": a, "evento": run["event"],
                          "inicio": x["run_started_at"], "fin": x["updated_at"], "resultado": x["conclusion"]})
    df = pd.DataFrame(filas)
    df["inicio"] = pd.to_datetime(df["inicio"]); df["fin"] = pd.to_datetime(df["fin"])
    df["duracion_min"] = ((df["fin"] - df["inicio"]).dt.total_seconds() / 60).round(2)
    return df.sort_values("inicio").reset_index(drop=True)


def fiabilidad(b: pd.DataFrame, desde: pd.Timestamp, hasta: pd.Timestamp) -> dict:
    v = b[(b["inicio"] >= desde) & (b["inicio"] <= hasta)]
    fallas, reparaciones = v[v["resultado"] == "failure"], []
    for _, f in fallas.iterrows():
        ok = b[(b["resultado"] == "success") & (b["inicio"] > f["inicio"])]
        fin = ok["fin"].iloc[0] if len(ok) else hasta
        reparaciones.append((fin - f["inicio"]).total_seconds() / 3600)
    periodo_h = (hasta - desde).total_seconds() / 3600
    caido_h = sum(reparaciones)
    n = len(fallas)
    mtbf = (periodo_h - caido_h) / n if n else None
    mttr = caido_h / n if n else 0.0
    disp = mtbf / (mtbf + mttr) if n else 1.0
    return {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "intentos": int(len(v)),
            "exitosos": int((v["resultado"] == "success").sum()), "fallas": n,
            "tasa_exito_pct": round(100 * (v["resultado"] == "success").mean(), 2) if len(v) else None,
            "mtbf_horas": round(mtbf, 2) if mtbf is not None else None, "mttr_horas": round(mttr, 3),
            "disponibilidad_pct": round(100 * disp, 3), "horas_observadas": round(periodo_h, 1)}


def objetivos(b: pd.DataFrame) -> dict:
    programadas = b[b["evento"] == "schedule"].drop_duplicates("run_id", keep="last").tail(4)
    man = pd.read_csv(RAIZ / "datos" / "bronce" / "manifiesto.csv", header=None,
                      names=["captura", "fuente", "serie", "archivo", "bytes", "sha256"])
    crudos = [p for p in (RAIZ / "datos" / "bronce").rglob("*") if p.is_file() and p.name != "manifiesto.csv"]
    registrados, integros = set(man["archivo"]), 0
    for p in crudos:
        fila = man[man["archivo"] == p.name]
        integros += int(len(fila) > 0 and hashlib.sha256(p.read_bytes()).hexdigest() == fila["sha256"].iloc[-1])
    lineas = sum(len([x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]) for p in (RAIZ / "src").glob("*.py"))
    defectos = {p.stem.split("-", 1)[1]: len(pd.read_csv(p)) for p in (RAIZ / "calidad").glob("defectos-*.csv")}
    dens = 100 * sum(defectos.values()) / lineas
    return {
        "obj1_ultimas_4_programadas_exitosas_pct": round(100 * (programadas["resultado"] == "success").mean(), 1),
        "obj2_archivos_bronce": len(crudos), "obj2_en_manifiesto": sum(p.name in registrados for p in crudos),
        "obj2_hash_coincide": integros, "obj2_pct": round(100 * integros / len(crudos), 2),
        "obj3_lineas_codigo_src": lineas, "obj3_defectos": defectos,
        "obj3_defectos_por_100_lineas": round(dens, 2), "obj3_cumple": dens <= 1.0,
    }


def main():
    b = bitacora()
    b.assign(inicio=b["inicio"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"), fin=b["fin"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")).to_csv(
        RAIZ / "calidad" / "bitacora_capturas.csv", index=False)
    ahora = pd.Timestamp(dt.datetime.now(dt.timezone.utc))
    m = {"generado": ahora.isoformat(timespec="seconds"),
         "total": fiabilidad(b, b["inicio"].min(), ahora),
         "ultimos_14_dias": fiabilidad(b, ahora - pd.Timedelta(days=14), ahora),
         "objetivos_e0": objetivos(b)}
    (RAIZ / "calidad" / "metricas.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=2))
    return 0 if m["ultimos_14_dias"]["disponibilidad_pct"] >= 95 else 1


if __name__ == "__main__":
    sys.exit(main())
