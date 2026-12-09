"""Elegir qué captura de Bronce usar (E3): la más reciente que cumpla su contrato.

Antes (E2) el pipeline tomaba siempre la última captura. Si llegaba dañada (JSON cortado,
zip sin el CSV, columnas renombradas por la fuente), el pipeline se caía con un error
de Python y esa semana no se generaba nada. Ahora:

- Si la captura más reciente no cumple el contrato de su fuente, se descarta con un AVISO
  y se usa la anterior. El motivo queda en el reporte.
- Si el hash no coincide con el manifiesto, NO hay respaldo: el archivo se alteró después
  de capturarse y el pipeline se detiene (linaje.ErrorIntegridad).
"""
import json
import pathlib
import sys
import zipfile

import linaje


class ErrorContrato(ValueError):
    """La captura no tiene la forma que el pipeline espera de esa fuente."""


# Errores que significan "esta captura está dañada", no "el código tiene un error".
DANADA = (ErrorContrato, json.JSONDecodeError, UnicodeDecodeError, zipfile.BadZipFile, KeyError, IndexError)


def elegir(raiz: pathlib.Path, fuente: str, serie: str, lector, patron: str = "*.json"):
    """Devuelve (ficha, resultado_del_lector, descartadas) de la captura válida más reciente.

    `lector(ruta, ficha)` lee la captura y lanza ErrorContrato si no cumple. Las capturas se
    prueban de la más nueva a la más vieja.
    """
    snaps = sorted((raiz / "datos" / "bronce" / fuente / serie).glob(patron))
    if not snaps:
        raise FileNotFoundError(f"no hay captura de {fuente}/{serie}")
    descartadas = []
    for ruta in reversed(snaps):
        ficha = linaje.ficha_archivo(raiz, ruta)        # integridad: si falla, se detiene todo
        try:
            return ficha, lector(ruta, ficha), descartadas
        except DANADA as e:
            motivo = f"{type(e).__name__}: {str(e)[:160]}"
            descartadas.append({"archivo_bronce": ficha["archivo_bronce"], "motivo": motivo})
            print(f"AVISO {fuente}/{serie}: se descarta {ruta.name} ({motivo})", file=sys.stderr)
    raise ErrorContrato(f"ninguna captura de {fuente}/{serie} cumple el contrato: {descartadas}")
