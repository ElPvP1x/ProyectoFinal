"""Una corrida del experimento E2: lee el DENUE de Bronce con una configuración y mide.

Se ejecuta en un proceso propio (lo lanza ejecutar.py) para que cada corrida empiece sin
caché de Python y la memoria pico sea sólo suya.

Factores que acepta (JSON en argv[1]):
  motor     "c" | "pyarrow"                  motor de lectura de pandas
  columnas  "todas" | "lista_blanca"         leer las 43 columnas o sólo las 10 de CAMPOS
  origen    "zip" | "csv" | "parquet"        zip tal como llega del INEGI, CSV ya descomprimido o Parquet
  tipos     "texto" | "inferidos"            dtype=str (como el pipeline) o que pandas infiera

Imprime una línea JSON: segundos, memoria pico (MB), filas de contabilidad y huella SHA-256
del resultado. La huella sirve para medir la tasa de error: toda configuración correcta debe
producir exactamente las mismas filas de contabilidad.
"""
import hashlib
import io
import json
import sys
import time
import zipfile

import pandas as pd
import psutil

CAMPOS = ["id", "codigo_act", "per_ocu", "cve_ent", "entidad", "cve_mun", "municipio",
          "latitud", "longitud", "fecha_alta"]
ACTIVIDADES = {"541211", "541219"}


def leer(cfg: dict, rutas: dict) -> pd.DataFrame:
    if cfg["origen"] == "parquet":
        cols = None if cfg["columnas"] == "todas" else [c.upper() for c in CAMPOS]
        df = pd.read_parquet(rutas["parquet"], columns=cols)
    else:
        if cfg["origen"] == "zip":
            with zipfile.ZipFile(rutas["zip"]) as z:
                nombre = next(n for n in z.namelist() if n.startswith("conjunto_de_datos/") and n.endswith(".csv"))
                fuente = io.BytesIO(z.read(nombre))
        else:
            fuente = rutas["csv"]
        opciones = dict(encoding="latin-1", engine=cfg["motor"])
        if cfg.get("tipos", "texto") == "texto":
            opciones["dtype"] = str
        if cfg["columnas"] == "lista_blanca":
            opciones["usecols"] = [c.upper() for c in CAMPOS]
        df = pd.read_csv(fuente, **opciones)
    df.columns = [c.lower() for c in df.columns]
    df = df.astype({"codigo_act": str})
    return df[df["codigo_act"].isin(ACTIVIDADES)][CAMPOS]


def huella(df: pd.DataFrame) -> str:
    # Se normaliza a texto para comparar configuraciones con tipos distintos
    t = df.astype(str).replace({"nan": "", "<NA>": "", "None": ""})
    t["latitud"] = pd.to_numeric(t["latitud"]).round(6).astype(str)
    t["longitud"] = pd.to_numeric(t["longitud"]).round(6).astype(str)
    for c in ("id", "cve_ent", "cve_mun"):   # la inferencia convierte "01" en 1: se compara el número
        t[c] = pd.to_numeric(t[c]).astype("int64").astype(str)
    t = t.sort_values("id").to_csv(index=False)
    return hashlib.sha256(t.encode()).hexdigest()[:16]


if __name__ == "__main__":
    cfg, rutas = json.loads(sys.argv[1]), json.loads(sys.argv[2])
    proc = psutil.Process()
    base = proc.memory_info().rss
    t0 = time.perf_counter()
    df = leer(cfg, rutas)
    seg = time.perf_counter() - t0
    info = proc.memory_info()
    pico = getattr(info, "peak_wset", info.rss)          # Windows: pico del conjunto de trabajo
    print(json.dumps({"segundos": round(seg, 4), "memoria_mb": round((pico - base) / 2**20, 1),
                      "filas": int(len(df)), "huella": huella(df)}))
