"""Corre los diseños del experimento E2 (ruta ingeniería) y guarda cada corrida.

Unidad experimental: una lectura completa del DENUE (sector 54, 112 mil establecimientos,
CSV de 63 MB dentro de un zip de 12 MB) desde Bronce hasta las filas de contabilidad.
Es la etapa más pesada del pipeline. Todo corre contra la copia local de Bronce: el
experimento no hace ninguna petición a sitios ajenos.

Diseños:
  factorial_2k3     2³ (motor × columnas × origen), 3 réplicas en 3 bloques, orden aleatorio dentro de cada bloque
  dos_factores      formato del bronce (zip, csv, parquet) × columnas (todas, lista blanca), 3 réplicas, aleatorio
  factorial_2k4     2⁴ completo (agrega tipos), 2 réplicas, aleatorio; la media fracción 2⁴⁻¹ (D = ABC) sale de él
  confirmacion      10 corridas de la combinación óptima y 10 de la configuración actual del pipeline

Los archivos intermedios (CSV descomprimido y Parquet) se crean en una carpeta temporal que se
borra al terminar: contienen las columnas personales del DENUE y nunca deben quedar en disco.

Uso:  python laboratorio/experimento/ejecutar.py [--diseno todos|factorial_2k3|...] [--semilla 2026]
Salida: laboratorio/resultados/e2_<diseño>.csv
"""
import argparse
import datetime
import itertools
import json
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parents[2]
RES = RAIZ / "laboratorio" / "resultados"
CORRIDA = pathlib.Path(__file__).with_name("corrida.py")

ACTUAL = {"motor": "c", "columnas": "lista_blanca", "origen": "zip", "tipos": "texto"}   # lo que hace src/denue.py


def preparar(tmp: pathlib.Path) -> dict:
    zip_ = sorted((RAIZ / "datos" / "bronce" / "inegi_denue" / "denue_sector54").glob("*.zip"))[-1]
    with zipfile.ZipFile(zip_) as z:
        nombre = next(n for n in z.namelist() if n.startswith("conjunto_de_datos/") and n.endswith(".csv"))
        (tmp / "denue.csv").write_bytes(z.read(nombre))
    df = pd.read_csv(tmp / "denue.csv", encoding="latin-1", dtype=str, engine="pyarrow")
    df.to_parquet(tmp / "denue.parquet", index=False)
    return {"zip": str(zip_), "csv": str(tmp / "denue.csv"), "parquet": str(tmp / "denue.parquet"),
            "captura": zip_.stem}


def correr(cfg: dict, rutas: dict) -> dict:
    r = subprocess.run([sys.executable, str(CORRIDA), json.dumps(cfg), json.dumps(rutas)],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        return {"segundos": None, "memoria_mb": None, "filas": None, "huella": "ERROR: " + r.stderr.strip().splitlines()[-1]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def plan(diseno: str, rng: random.Random) -> list[dict]:
    filas = []
    if diseno == "factorial_2k3":
        trat = [dict(motor=a, columnas=b, origen=c, tipos="texto")
                for a, b, c in itertools.product(["c", "pyarrow"], ["todas", "lista_blanca"], ["zip", "csv"])]
        for bloque in (1, 2, 3):                       # cada réplica es un bloque (momento distinto de la máquina)
            orden = trat[:]; rng.shuffle(orden)
            filas += [dict(t, bloque=bloque) for t in orden]
    elif diseno == "dos_factores":
        trat = [dict(motor="pyarrow", columnas=b, origen=f, tipos="texto")
                for f, b in itertools.product(["zip", "csv", "parquet"], ["todas", "lista_blanca"])]
        todas = [dict(t, replica=r) for t in trat for r in (1, 2, 3)]
        rng.shuffle(todas); filas = todas
    elif diseno == "factorial_2k4":
        trat = [dict(motor=a, columnas=b, origen=c, tipos=d) for a, b, c, d in
                itertools.product(["c", "pyarrow"], ["todas", "lista_blanca"], ["zip", "csv"], ["texto", "inferidos"])]
        todas = [dict(t, replica=r) for t in trat for r in (1, 2)]
        rng.shuffle(todas); filas = todas
    elif diseno == "confirmacion":
        optimo = json.loads((RES / "e2_optimo.json").read_text(encoding="utf-8"))["configuracion"]
        todas = [dict(optimo, grupo="optimo") for _ in range(10)] + [dict(ACTUAL, grupo="actual") for _ in range(10)]
        rng.shuffle(todas); filas = todas
    return filas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diseno", default="todos")
    ap.add_argument("--semilla", type=int, default=2026)
    a = ap.parse_args()
    disenos = ["factorial_2k3", "dos_factores", "factorial_2k4"] if a.diseno == "todos" else [a.diseno]
    rng = random.Random(a.semilla)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tdl_e2_"))
    try:
        rutas = preparar(tmp)
        correr(ACTUAL, rutas)                         # calentamiento: no se registra
        for d in disenos:
            corridas = plan(d, rng)
            for i, cfg in enumerate(corridas, 1):
                factores = {k: cfg[k] for k in ("motor", "columnas", "origen", "tipos")}
                cfg.update(correr(factores, rutas), orden=i, captura=rutas["captura"],
                           hora=datetime.datetime.now().isoformat(timespec="seconds"))
                print(d, i, len(corridas), {k: cfg[k] for k in ("motor", "columnas", "origen", "tipos", "segundos")}, flush=True)
            pd.DataFrame(corridas).to_csv(RES / f"e2_{d}.csv", index=False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
