"""Comparativa antes / después del pipeline (E3): tiempo por etapa y memoria.

"Antes" es el código del tag e2; "después" es el código actual. Las dos versiones corren
sobre la MISMA copia de Bronce, cada una en una carpeta temporal, en procesos separados.

  frío      Plata, Oro y geo desde cero (sin salidas previas)
  caliente  segunda corrida con los mismos insumos (lo normal en el workflow semanal:
            el DENUE cambia cada semestre). Sólo "después" tiene procesamiento incremental.

Uso:
  python bench/benchmark.py --datos <raiz con datos/bronce> [--reps 5] [--antes e2]

Resultados: docs/E3/benchmark_corridas.csv, docs/E3/benchmark_resumen.csv, docs/E3/benchmark.png
"""
import argparse
import io
import json
import pathlib
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "E3"
GENERADOS = ("datos/plata", "datos/oro", "datos/cuarentena", "datos/estado_incremental.json")

# Parche mínimo para que la línea base (E2) pueda leer el DENUE del 20-nov-2026, que cambió sus
# columnas a MAYÚSCULAS. Sin él, "antes" se cae y no habría nada que medir (ver inyeccion_fallas.py).
PARCHE_ANTES = ('usecols=CAMPOS)', 'usecols=lambda c: c.lower() in CAMPOS).rename(columns=str.lower)')


def preparar(version: str, ref: str, datos: pathlib.Path, destino: pathlib.Path):
    if version == "antes":
        tar = subprocess.run(["git", "archive", ref, "src", "config"], cwd=RAIZ, capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(destino, filter="data")
        d = destino / "src" / "denue.py"
        d.write_text(d.read_text(encoding="utf-8").replace(*PARCHE_ANTES), encoding="utf-8")
    else:
        shutil.copytree(RAIZ / "src", destino / "src", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(RAIZ / "config", destino / "config")
    shutil.copytree(datos / "datos" / "bronce", destino / "datos" / "bronce")
    (destino / "docs" / "E2").mkdir(parents=True)


def limpiar(raiz: pathlib.Path):
    for g in GENERADOS:
        p = raiz / g
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)


def correr(raiz: pathlib.Path, memoria=False) -> dict:
    args = [sys.executable, str(RAIZ / "bench" / "_correr.py"), str(raiz)] + (["--memoria"] if memoria else [])
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(f"falló la corrida en {raiz}:\n{r.stderr[-2000:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", type=pathlib.Path, default=RAIZ)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--antes", default="e2")
    a = ap.parse_args()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bench_"))
    raices = {}
    for v in ("antes", "despues"):
        raices[v] = tmp / v
        preparar(v, a.antes, a.datos.resolve(), raices[v])

    for v in ("antes", "despues"):           # calentamiento: compila .pyc y llena la caché del disco; no se mide
        limpiar(raices[v])
        correr(raices[v])

    filas = []
    for rep in range(1, a.reps + 1):
        for v in ("antes", "despues"):
            limpiar(raices[v])
            r = correr(raices[v])
            filas.append({"version": v, "modo": "frio", "rep": rep, **r})
            print(f"rep {rep} {v} frio: plata {r['plata']['s']:.2f}s oro {r['oro']['s']:.2f}s geo {r['geo']['s']:.2f}s "
                  f"RSS {r['rss_pico_mib']:.0f} MiB", flush=True)
        r = correr(raices["despues"])          # segunda corrida, insumos iguales
        filas.append({"version": "despues", "modo": "caliente", "rep": rep, **r})
        print(f"rep {rep} despues caliente: geo {r['geo']['s']:.2f}s RSS {r['rss_pico_mib']:.0f} MiB", flush=True)

    memoria = {}
    for v in ("antes", "despues"):
        limpiar(raices[v])
        memoria[v] = correr(raices[v], memoria=True)
    memoria["despues_caliente"] = correr(raices["despues"], memoria=True)

    import pandas as pd
    largo = []
    for f in filas:
        for etapa in ("importar", "plata", "oro", "geo"):
            largo.append({"version": f["version"], "modo": f["modo"], "rep": f["rep"], "etapa": etapa, "segundos": f[etapa]["s"]})
        largo.append({"version": f["version"], "modo": f["modo"], "rep": f["rep"], "etapa": "total",
                      "segundos": sum(f[e]["s"] for e in ("importar", "plata", "oro", "geo"))})
        largo.append({"version": f["version"], "modo": f["modo"], "rep": f["rep"], "etapa": "rss_pico_mib",
                      "segundos": f["rss_pico_mib"]})
    df = pd.DataFrame(largo)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA / "benchmark_corridas.csv", index=False)

    med = df.groupby(["version", "modo", "etapa"])["segundos"].median().unstack("etapa")
    resumen = []
    for etapa in ("plata", "oro", "geo", "total", "rss_pico_mib"):
        antes = med.loc[("antes", "frio"), etapa]
        for modo in ("frio", "caliente"):
            desp = med.loc[("despues", modo), etapa]
            resumen.append({"medida": etapa if etapa == "rss_pico_mib" else f"tiempo_{etapa}_s", "modo_despues": modo,
                            "antes": round(antes, 3), "despues": round(desp, 3),
                            "cambio_pct": round(100 * (desp - antes) / antes, 1)})
    for etapa in ("plata", "oro", "geo"):
        for modo, clave in (("frio", "despues"), ("caliente", "despues_caliente")):
            antes, desp = memoria["antes"][etapa]["pico_mib"], memoria[clave][etapa]["pico_mib"]
            resumen.append({"medida": f"memoria_python_{etapa}_mib", "modo_despues": modo, "antes": round(antes, 1),
                            "despues": round(desp, 1), "cambio_pct": round(100 * (desp - antes) / antes, 1)})
    res = pd.DataFrame(resumen)
    res.to_csv(SALIDA / "benchmark_resumen.csv", index=False)
    (SALIDA / "benchmark_entorno.json").write_text(json.dumps({
        "repeticiones": a.reps, "estadistico": "mediana", "linea_base": a.antes,
        "python": platform.python_version(), "sistema": platform.platform(), "procesador": platform.processor(),
        "parche_linea_base": "lectura de columnas del DENUE sin distinguir mayúsculas (ver PARCHE_ANTES)"},
        indent=2, ensure_ascii=False), encoding="utf-8")
    print(res.to_string(index=False))
    grafica(med, memoria)
    shutil.rmtree(tmp, ignore_errors=True)


def grafica(med, memoria):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    etapas = ["plata", "oro", "geo"]
    series = [("Antes (e2)", med.loc[("antes", "frio")], "#9a9a9a"),
              ("Después, desde cero", med.loc[("despues", "frio")], "#4a7fb5"),
              ("Después, insumos sin cambios", med.loc[("despues", "caliente")], "#1f3d5c")]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8))
    ancho = 0.27
    for i, (nombre, m, color) in enumerate(series):
        axs[0].bar([j + (i - 1) * ancho for j in range(3)], [m[e] for e in etapas], ancho, label=nombre, color=color)
    axs[0].set_xticks(range(3), ["Plata", "Oro", "Geo (OSM + DENUE + mapas)"])
    axs[0].set_ylabel("segundos (mediana)")
    axs[0].set_title("Tiempo por etapa", loc="left")
    axs[0].legend(frameon=False, fontsize=8)
    claves = [("antes", "#9a9a9a"), ("despues", "#4a7fb5"), ("despues_caliente", "#1f3d5c")]
    for i, (k, color) in enumerate(claves):
        axs[1].bar([j + (i - 1) * ancho for j in range(3)], [memoria[k][e]["pico_mib"] for e in etapas], ancho, color=color)
    axs[1].set_xticks(range(3), ["Plata", "Oro", "Geo"])
    axs[1].set_ylabel("MiB")
    axs[1].set_title("Pico de memoria asignada por etapa", loc="left")
    for ax in axs:
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(SALIDA / "benchmark.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
