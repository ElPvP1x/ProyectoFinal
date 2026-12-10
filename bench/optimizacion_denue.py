"""Optimización medida (E4): lectura del DENUE antes y después de aplicar el óptimo del experimento.

"Antes" es src/denue.py en el commit indicado (por omisión 2460ea1: motor C por bloques).
"Después" es src/denue.py actual (pyarrow con lista blanca). Las dos versiones leen la MISMA
captura de Bronce, cada corrida en un proceso nuevo, alternadas en orden aleatorio con semilla fija.
Se compara también la huella SHA-256 de las filas: la optimización no debe cambiar ningún dato.

Uso:    python bench/optimizacion_denue.py [--reps 10] [--antes 2460ea1]
Salida: docs/E4/optimizacion_denue.csv y docs/E4/optimizacion_denue.json
"""
import argparse
import json
import pathlib
import random
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy import stats

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "E4"

HIJO = r'''
import hashlib, importlib.util, json, pathlib, sys, time
import psutil
sys.path.insert(0, sys.argv[3])                       # src/, por "from capturas import ..."
spec = importlib.util.spec_from_file_location("denue_v", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
p = psutil.Process(); base = p.memory_info().rss
t0 = time.perf_counter(); df = m.leer_csv(pathlib.Path(sys.argv[2])); seg = time.perf_counter() - t0
info = p.memory_info(); pico = getattr(info, "peak_wset", info.rss)
h = hashlib.sha256(df.sort_values("id").to_csv(index=False).encode()).hexdigest()[:16]
print(json.dumps({"segundos": seg, "memoria_mb": (pico - base) / 2**20, "filas": len(df), "huella": h}))
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--antes", default="2460ea1")
    a = ap.parse_args()
    zips = sorted((RAIZ / "datos" / "bronce" / "inegi_denue").rglob("*.zip"))
    captura = zips[-1]
    with tempfile.TemporaryDirectory() as tmp:
        antes = pathlib.Path(tmp) / "denue_antes.py"
        antes.write_text(subprocess.run(["git", "show", f"{a.antes}:src/denue.py"], cwd=RAIZ, capture_output=True,
                                        text=True, encoding="utf-8", check=True).stdout, encoding="utf-8")
        versiones = {"antes": antes, "despues": RAIZ / "src" / "denue.py"}
        orden = [v for v in versiones for _ in range(a.reps)]
        random.Random(2026).shuffle(orden)
        for v in versiones:      # calentamiento: la primera lectura trae el zip a la caché del sistema
            subprocess.run([sys.executable, "-c", HIJO, str(versiones[v]), str(captura), str(RAIZ / "src")], check=True,
                           capture_output=True)
        filas = []
        for i, v in enumerate(orden, 1):
            r = subprocess.run([sys.executable, "-c", HIJO, str(versiones[v]), str(captura), str(RAIZ / "src")],
                               capture_output=True, text=True, check=True)
            filas.append({"orden": i, "version": v, **json.loads(r.stdout.strip().splitlines()[-1])})
    df = pd.DataFrame(filas)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df.round(4).to_csv(SALIDA / "optimizacion_denue.csv", index=False)
    g = df.groupby("version")
    t_a, t_d = df.loc[df.version == "antes", "segundos"], df.loc[df.version == "despues", "segundos"]
    # Reducción relativa con IC 95 % sobre log(tiempo), como en el experimento
    la, ld = np.log(t_a), np.log(t_d)
    dif = ld.mean() - la.mean()
    ee = np.sqrt(la.var(ddof=1) / len(la) + ld.var(ddof=1) / len(ld))
    welch = stats.ttest_ind(ld, la, equal_var=False)
    gl = welch.df if hasattr(welch, "df") else len(la) + len(ld) - 2
    tcrit = stats.t.ppf(0.975, gl)
    res = {
        "captura_bronce": captura.relative_to(RAIZ).as_posix(), "reps_por_version": a.reps, "commit_antes": a.antes,
        "segundos_media": g["segundos"].mean().round(4).to_dict(), "segundos_de": g["segundos"].std().round(4).to_dict(),
        "memoria_mb_media": g["memoria_mb"].mean().round(1).to_dict(),
        "reduccion_tiempo_pct": round(100 * (1 - np.exp(dif)), 1),
        "reduccion_ic95_pct": [round(100 * (1 - np.exp(dif + tcrit * ee)), 1), round(100 * (1 - np.exp(dif - tcrit * ee)), 1)],
        "welch_p": float(f"{welch.pvalue:.2e}"),
        "mismas_filas": bool(df["huella"].nunique() == 1), "filas": int(df["filas"].iloc[0]),
    }
    (SALIDA / "optimizacion_denue.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
