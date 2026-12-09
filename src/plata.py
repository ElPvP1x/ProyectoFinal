"""Bronce -> Plata: lee la captura mas reciente de cada serie, pasa la puerta de calidad,
manda lo invalido a cuarentena y limpia lo valido (faltantes, atipicos)."""
import json
import pathlib

import numpy as np
import pandas as pd

import calidad
import limpieza

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CALENDARIO = {  # frecuencia esperada de cada serie
    "tipo_cambio_fix_usd_mxn_diario": "B",   # dias habiles
    "tiie_28_dias_diaria": "B",
    "valor_udis_diario": "D",                # todos los dias
    "inpc_general_mensual": "MS",
    "inpc_general_inegi_mensual": "MS",
}


SERIES_TABULARES = ("banxico_sie", "inegi_bie")  # las geoespaciales tienen su propio flujo (geo.py)


def parsear(ruta: pathlib.Path, ficha: dict | None = None) -> pd.DataFrame:
    """Lee una captura de Banxico o INEGI. Lanza ErrorContrato si no tiene la forma esperada."""
    from capturas import ErrorContrato
    d = json.loads(ruta.read_text(encoding="utf-8"))
    if "bmx" in d:      # Banxico: fecha dd/mm/aaaa, dato como texto
        obs = [(o.get("fecha"), o.get("dato")) for o in d["bmx"]["series"][0].get("datos", [])]
        fmt = "%d/%m/%Y"
    elif "Series" in d:  # INEGI: TIME_PERIOD aaaa/mm, OBS_VALUE como texto
        obs = [(o.get("TIME_PERIOD"), o.get("OBS_VALUE")) for o in d["Series"][0]["OBSERVATIONS"]]
        fmt = "%Y/%m"
    else:
        raise ErrorContrato("la captura no es de Banxico ni de INEGI")
    if not obs:
        raise ErrorContrato("la captura no trae observaciones")
    df = pd.DataFrame(obs, columns=["fecha_texto", "dato_texto"]).astype(str)
    df["fecha"] = pd.to_datetime(df["fecha_texto"], format=fmt, errors="coerce")
    df["valor"] = pd.to_numeric(df["dato_texto"].str.replace(",", "", regex=False), errors="coerce")
    return df


def capturas_tabulares(raiz=RAIZ) -> list[tuple[dict, pd.DataFrame, list]]:
    """Por cada serie: (ficha de linaje, observaciones, capturas descartadas).

    E3: se usa la captura más reciente que cumpla el contrato (capturas.elegir). Antes se
    tomaba siempre la última y un JSON cortado tumbaba todo el pipeline.
    """
    import capturas
    salida = []
    for carpeta in sorted((raiz / "datos" / "bronce").glob("*/*")):
        if not carpeta.is_dir() or carpeta.parent.name not in SERIES_TABULARES or not any(carpeta.glob("*.json")):
            continue
        salida.append(capturas.elegir(raiz, carpeta.parent.name, carpeta.name, parsear))
    return salida


def procedencia(raiz=RAIZ, elegidas=None) -> pd.DataFrame:
    """Linaje de cada serie: que archivo de Bronce se uso, su hash y su fecha de ingesta.

    El hash se recalcula sobre el archivo y se compara con datos/bronce/manifiesto.csv:
    si no coincide, el archivo cambio despues de la captura y el pipeline se detiene.
    """
    elegidas = capturas_tabulares(raiz) if elegidas is None else elegidas
    cols = ["fuente", "serie", "archivo_bronce", "sha256_bronce", "fecha_ingesta"]
    return pd.DataFrame([f for f, _, _ in elegidas], columns=cols)


def leer_bronce(raiz=RAIZ, elegidas=None) -> pd.DataFrame:
    """Tabla larga con el TEXTO tal como llego mas campos parseados. Armoniza Banxico e INEGI."""
    elegidas = capturas_tabulares(raiz) if elegidas is None else elegidas
    partes = [df.assign(fuente=f["fuente"], serie=f["serie"], captura=pathlib.Path(f["archivo_bronce"]).stem)
              for f, df, _ in elegidas]
    cols = ["fuente", "serie", "fecha", "valor", "fecha_texto", "dato_texto", "captura"]
    return pd.concat(partes, ignore_index=True)[cols] if partes else pd.DataFrame(columns=cols)


def limpiar_serie(df: pd.DataFrame, freq: str):
    s = df.set_index("fecha")["valor"].sort_index()
    s = limpieza.reindexar_calendario(s, freq)
    diag = limpieza.diagnostico_faltantes(s)
    ev = limpieza.evaluar_imputacion(s)
    mejor = ev.loc[0, "metodo"] if diag["faltantes"] else "no aplica"
    limpia = limpieza.imputar(s, mejor) if diag["faltantes"] else s
    var = np.log(limpia).diff()
    at = limpieza.marcar_atipicos(var)
    out = pd.DataFrame({"valor": s, "imputado": s.isna(), "valor_limpio": limpia, "variacion_log": var})
    out = out.join(at)
    out["variacion_winsor"] = limpieza.winsorizar(var, at.attrs["limite_inf"], at.attrs["limite_sup"])
    out.index.name = "fecha"
    info = {"faltantes": diag, "imputacion_evaluada": ev.round(5).to_dict("records"), "metodo_imputacion": mejor,
            "atipicos": {c: int(out[c].fillna(False).sum()) for c in
                         ["atipico_iqr", "atipico_zrobusto", "atipico_iforest"]}
                        | {"consenso_2_o_mas": int((out["n_detectores"] >= 2).sum())},
            "limites_iqr": [at.attrs["limite_inf"], at.attrs["limite_sup"]]}
    return out, info


def ejecutar(raiz=RAIZ, hoy=None) -> dict:
    import incremental
    elegidas = capturas_tabulares(raiz)
    # E3: si las capturas elegidas, el codigo y el dia son los mismos de la corrida anterior, Plata ya esta al dia
    dia = str((hoy or pd.Timestamp.today()).date())
    h = incremental.huella([f["sha256_bronce"] for f, _, _ in elegidas] + [dia],
                           ["plata.py", "limpieza.py", "calidad.py", "capturas.py"])
    salidas = [raiz / "datos" / "plata" / f"{f['serie']}.csv" for f, _, _ in elegidas]
    salidas += [raiz / "datos" / "plata" / "reporte.json", raiz / "datos" / "cuarentena" / "cuarentena.csv"]
    if incremental.vigente(raiz, "plata", h, salidas):
        rep = json.loads((raiz / "datos" / "plata" / "reporte.json").read_text(encoding="utf-8"))
        return rep | {"reutilizado": True}
    bronce = leer_bronce(raiz, elegidas)
    validos, cuarentena = calidad.compuerta(bronce, hoy)
    dq = raiz / "datos" / "cuarentena"
    dp = raiz / "datos" / "plata"
    dq.mkdir(parents=True, exist_ok=True)
    dp.mkdir(parents=True, exist_ok=True)
    cuarentena.to_csv(dq / "cuarentena.csv", index=False, encoding="utf-8")
    reporte = {"registros_bronce": int(len(bronce)), "validos": int(len(validos)), "cuarentena": int(len(cuarentena)),
               "pct_cuarentena": round(100 * len(cuarentena) / max(len(bronce), 1), 4),
               "motivos": cuarentena["motivo"].str.split(" [", regex=False).str[0].value_counts().to_dict() if len(cuarentena) else {},
               "series": {}}
    reporte["capturas_descartadas"] = [d for _, _, desc in elegidas for d in desc]
    proc = procedencia(raiz, elegidas).set_index("serie")
    for serie, df in validos.groupby("serie"):
        out, info = limpiar_serie(df, CALENDARIO[serie])
        # Linaje por registro: de donde salio cada fila de Plata
        p = proc.loc[serie]
        out["origen"] = np.where(out["imputado"], "imputado (interpolacion)", "bronce")
        out["fecha_ingesta"] = p["fecha_ingesta"]
        out["archivo_bronce"] = p["archivo_bronce"]
        out["sha256_bronce"] = p["sha256_bronce"]
        info["linaje"] = p.to_dict()
        out.to_csv(dp / f"{serie}.csv", encoding="utf-8")
        info["registros"] = int(len(df))
        reporte["series"][serie] = info
    (dp / "reporte.json").write_text(json.dumps(reporte, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    incremental.guardar(raiz, "plata", h)
    return reporte
