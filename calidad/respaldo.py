"""Respaldo de la capa Bronce y prueba de restauración.

Bronce es la única capa que no se puede regenerar: Plata y Oro salen de ella, pero una captura
de hace un mes ya no se puede volver a pedir igual a la fuente. Este script:

1. empaqueta datos/bronce en un .tar.gz con su lista SHA-256,
2. lo restaura en una carpeta temporal distinta y
3. comprueba que cada archivo restaurado coincide byte por byte con el hash del manifiesto.

Un respaldo que no se ha restaurado no está probado. La integración continua lo corre cada semana
y guarda el paquete como artefacto de GitHub Actions (90 días); además, cada clon del repositorio
es una copia completa de Bronce con su historial.

Uso:  python calidad/respaldo.py [--destino carpeta]
"""
import argparse
import hashlib
import json
import pathlib
import sys
import tarfile
import tempfile
import time

import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parents[1]
BRONCE = RAIZ / "datos" / "bronce"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--destino", default=tempfile.gettempdir())
    a = ap.parse_args()
    sello = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    paquete = pathlib.Path(a.destino) / f"bronce_{sello}.tar.gz"
    t0 = time.perf_counter()
    with tarfile.open(paquete, "w:gz") as tar:
        tar.add(BRONCE, arcname="bronce")
    t_resp = time.perf_counter() - t0

    man = pd.read_csv(BRONCE / "manifiesto.csv", header=None, names=["captura", "fuente", "serie", "archivo", "bytes", "sha256"])
    esperado = dict(zip(man["archivo"], man["sha256"]))
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(paquete) as tar:
            tar.extractall(tmp, filter="data")
        restaurados = [p for p in (pathlib.Path(tmp) / "bronce").rglob("*") if p.is_file() and p.name != "manifiesto.csv"]
        malos = [p.name for p in restaurados if esperado.get(p.name) != sha(p)]
        originales = [p for p in BRONCE.rglob("*") if p.is_file() and p.name != "manifiesto.csv"]
    t_rest = time.perf_counter() - t0
    r = {"paquete": paquete.name, "mb": round(paquete.stat().st_size / 2**20, 2), "archivos_originales": len(originales),
         "archivos_restaurados": len(restaurados), "hash_distinto": malos, "segundos_respaldo": round(t_resp, 2),
         "segundos_restauracion_y_verificacion": round(t_rest, 2),
         "resultado": "OK" if not malos and len(restaurados) == len(originales) else "FALLA"}
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r["resultado"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
