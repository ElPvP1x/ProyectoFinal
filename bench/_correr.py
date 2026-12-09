"""Corre las etapas del pipeline de UNA versión del código y mide cada una. Lo llama bench/benchmark.py.

Uso: python bench/_correr.py <raiz> [--memoria]
  sin --memoria: tiempo por etapa (perf_counter) y pico de memoria del proceso (RSS)
  con --memoria: pico de memoria asignada por Python en cada etapa (tracemalloc; más lento)
Imprime una línea JSON.
"""
import json
import os
import pathlib
import sys
import time
import tracemalloc

raiz = pathlib.Path(sys.argv[1]).resolve()
memoria = "--memoria" in sys.argv
sys.path.insert(0, str(raiz / "src"))
os.chdir(raiz)

res = {}
t = time.perf_counter()
import geo
import oro
import plata  # noqa: E402

res["importar"] = {"s": time.perf_counter() - t}

for nombre, f in [("plata", lambda: plata.ejecutar(raiz)),
                  ("oro", lambda: oro.ejecutar(raiz)),
                  ("geo", lambda: geo.ejecutar(raiz, con_mapa=True))]:
    if memoria:
        tracemalloc.start()
    t = time.perf_counter()
    f()
    res[nombre] = {"s": time.perf_counter() - t}
    if memoria:
        res[nombre]["pico_mib"] = tracemalloc.get_traced_memory()[1] / 2**20
        tracemalloc.stop()

import psutil  # noqa: E402

mi = psutil.Process().memory_info()
res["rss_pico_mib"] = getattr(mi, "peak_wset", None) or mi.rss
if sys.platform != "win32":
    import resource
    res["rss_pico_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
res["rss_pico_mib"] /= 2**20
print(json.dumps(res))
