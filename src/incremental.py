"""Procesamiento incremental (E3): no repetir una etapa si sus insumos y su código no cambiaron.

Cada etapa tiene una huella: SHA-256 de los hashes de sus archivos de Bronce más el
contenido de los módulos de código que la producen. Si la huella coincide con la de la
corrida anterior y las salidas siguen en disco, la etapa se reutiliza.

El DENUE se publica cada semestre, pero el workflow corre cada semana: sin esto, cada lunes
se volvía a leer el zip de 63 MB y a cruzar 17 mil puntos con los polígonos para obtener
exactamente el mismo resultado.

El estado vive en datos/estado_incremental.json, que se versiona junto con las salidas.
Para forzar el recálculo: variable de entorno FORZAR=1.
"""
import hashlib
import json
import os
import pathlib

SRC = pathlib.Path(__file__).resolve().parent


def _ruta(raiz) -> pathlib.Path:
    return raiz / "datos" / "estado_incremental.json"


def huella(hashes_bronce: list[str], modulos: list[str]) -> str:
    h = hashlib.sha256()
    for x in hashes_bronce:
        h.update(x.encode())
    for m in modulos:
        h.update((SRC / m).read_bytes())
    return h.hexdigest()


def vigente(raiz, etapa: str, valor: str, salidas: list[pathlib.Path]) -> bool:
    if os.environ.get("FORZAR") == "1":
        return False
    try:
        estado = json.loads(_ruta(raiz).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return False
    return estado.get(etapa) == valor and all(p.exists() for p in salidas)


def guardar(raiz, etapa: str, valor: str):
    ruta = _ruta(raiz)
    try:
        estado = json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        estado = {}
    estado[etapa] = valor
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(estado, indent=2, sort_keys=True) + "\n", encoding="utf-8")
