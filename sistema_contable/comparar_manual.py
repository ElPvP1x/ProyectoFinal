# -*- coding: utf-8 -*-
"""
comparar_manual.py — Corrida en paralelo: el sistema contra el Excel hecho a mano.

Para validar el auditor sin riesgo se toma un mes ya cerrado de un cliente, se procesa
con el sistema y se compara, factura por factura (UUID), contra el Excel que la contadora
hizo a mano. Cada diferencia es una de dos cosas:

  * un error del sistema  -> se corrige el código o la configuración;
  * una regla de ella que el sistema no tiene -> se anota y se agrega.

Cómo sabe qué contó ella (se detecta solo; se puede forzar con --modo):
  columna    su Excel tiene una columna que dice si la factura se deduce
             («Deducible», «Suma», «Se deduce», «Aplica», «Cuenta»...: SI/NO, X, 1/0)
             o un importe deducible por factura («Importe deducible», «Monto deducible»)
  presencia  no hay esa columna: lo que dejó en su Excel es lo que contó y lo que borró
             es lo que descartó (así se «depura» a mano)

Uso:
  python comparar_manual.py --manual "Agosto a mano.xlsx" --sistema "Agosto depurado.xlsx"
  python comparar_manual.py --manual "Agosto a mano.xlsx" --entradas descargas/AAA010101AAA/recibidos
  opciones: --modo auto|columna|presencia  --tolerancia 1.0  --salida comparacion.xlsx

El resultado es un Excel con: Resumen, Diferencias (con una columna «Decisión» para
anotar qué fue cada una), Solo en el sistema, Solo a mano y Coinciden.
Los Excel de clientes reales se guardan en trabajo/ (no se sube al repositorio).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

import procesador_cfdi as P

# Encabezados (normalizados) que dicen si ella contó la factura
COLUMNAS_DECISION = {"deducible", "deduce", "se deduce", "suma", "sumar", "aplica", "cuenta",
                     "considerar", "considerada", "incluir", "incluida", "acepta", "aceptada",
                     "deducir", "es deducible", "deducible si no", "valida"}
# Encabezados (normalizados) con el importe que ella dedujo de cada factura
COLUMNAS_IMPORTE_MANUAL = {"importe deducible", "monto deducible", "deducible importe",
                           "importe a deducir", "monto a deducir", "total deducible",
                           "gasto deducible", "importe deduccion"}
COLUMNAS_IVA_MANUAL = {"iva acreditable", "iva acreditado", "iva a acreditar", "acreditable"}

SI = {"si", "s", "x", "1", "true", "verdadero", "ok", "deducible", "suma", "aplica", "✓", "✔", "yes"}
NO = {"no", "n", "0", "false", "falso", "", "nan", "none", "no deducible", "no suma", "no aplica"}

DECISIONES = ["Error del sistema", "Regla nueva", "Error a mano", "Correcto así", "Revisar"]


def _uuid(valor: Any) -> str:
    return str(valor or "").strip().upper().replace("{", "").replace("}", "")


def _num(valor: Any) -> float:
    try:
        return float(P.a_numero(valor))
    except Exception:
        return 0.0


def _si_no(valor: Any) -> Optional[bool]:
    t = P.normalizar(valor)
    if t in SI:
        return True
    if t in NO:
        return False
    n = _num(valor)
    return True if n > 0 else None


# ---------------------------------------------------------------------------
# Lado del sistema
# ---------------------------------------------------------------------------
def leer_sistema(sistema: Optional[str], entradas: Optional[List[str]],
                 config: Dict[str, Any]) -> pd.DataFrame:
    """UUID, Suma (bool), importe e IVA que el sistema dedujo, y por qué."""
    if sistema:
        hojas = pd.read_excel(sistema, sheet_name=None)
        if "Detalle Completo" not in hojas:
            raise ValueError(f"{os.path.basename(sistema)} no parece un Excel depurado del sistema "
                             "(falta la hoja «Detalle Completo»). Usa --entradas con los XML o el Excel crudo.")
        d = hojas["Detalle Completo"]
        d = d[d["UUID"].notna()].copy()
        d["_suma"] = d["Suma"].astype(str).str.upper().eq("SI")
    else:
        d, _, _ = P.procesar_archivos(entradas, config)
        d = d.copy()
        d["_suma"] = d["_Suma"].astype(bool)
    d["_uuid"] = d["UUID"].map(_uuid)
    d["_importe"] = d.get("Importe Computado", d.get("Total", 0)).map(_num).where(d["_suma"], 0.0)
    d["_iva"] = d["IVA Acreditable"].map(_num) if "IVA Acreditable" in d else 0.0
    keep = ["_uuid", "_suma", "_importe", "_iva"] + [c for c in (
        "Origen", "Fecha Emision", "RFC Emisor", "Nombre Emisor", "Descripcion", "Forma Pago",
        "Metodo Pago", "Uso CFDI", "Total", "Clasificacion", "Regla Aplicada", "Motivo de Rechazo",
        "Alertas") if c in d.columns]
    d = d[keep]
    # Un UUID puede aparecer en dos archivos (la factura en Emitidas y su REP en Pagos): se suman
    agg = {"_suma": "max", "_importe": "sum", "_iva": "sum"}
    agg |= {c: "first" for c in keep if c not in agg and c != "_uuid"}
    return d.groupby("_uuid", as_index=False).agg(agg)


# ---------------------------------------------------------------------------
# Lado manual
# ---------------------------------------------------------------------------
def _buscar(columnas: List[str], candidatos: set) -> Optional[str]:
    for c in columnas:
        if P.normalizar_encabezado(c) in candidatos:
            return c
    return None


def leer_manual(rutas: List[str], config: Dict[str, Any], modo: str = "auto"
                ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """UUID y, si se puede saber, si ella lo contó, con qué importe y qué IVA."""
    marcos, info = [], {"hojas": [], "modo": None, "avisos": []}
    for ruta in rutas:
        for df, diag in P.leer_hojas_excel(ruta, config):
            if "UUID" not in df.columns:
                continue
            cols = [str(c) for c in df.columns]
            c_dec, c_imp, c_iva = (_buscar(cols, COLUMNAS_DECISION), _buscar(cols, COLUMNAS_IMPORTE_MANUAL),
                                   _buscar(cols, COLUMNAS_IVA_MANUAL))
            m = pd.DataFrame({"_uuid": df["UUID"].map(_uuid)})
            m["_total_manual"] = df["Total"].map(_num) if "Total" in df else 0.0
            if c_dec:
                m["_suma_m"] = df[c_dec].map(_si_no)
            elif c_imp:
                m["_suma_m"] = df[c_imp].map(_num) > 0
            else:
                m["_suma_m"] = None
            if c_imp:
                m["_importe_m"] = df[c_imp].map(_num)
            else:
                m["_importe_m"] = None
            m["_iva_m"] = df[c_iva].map(_num) if c_iva else None
            m["_hoja_manual"] = f"{os.path.basename(ruta)} › {diag.get('hoja') or ''}"
            info["hojas"].append({"hoja": m["_hoja_manual"].iloc[0] if len(m) else ruta, "filas": int(len(m)),
                                  "columna_decision": c_dec, "columna_importe": c_imp, "columna_iva": c_iva})
            marcos.append(m[m["_uuid"].str.len() >= 32])
    if not marcos:
        raise ValueError("Ninguna hoja del Excel a mano tiene una columna de UUID (folio fiscal).")
    m = pd.concat(marcos, ignore_index=True)
    tiene_columna = m["_suma_m"].notna().any()
    if modo == "auto":
        modo = "columna" if tiene_columna else "presencia"
    if modo == "columna" and not tiene_columna:
        raise ValueError("Se pidió --modo columna pero el Excel no tiene una columna de «Deducible» "
                         "ni de importe deducible. Usa --modo presencia.")
    if modo == "presencia":
        m["_suma_m"] = True
        info["avisos"].append("Modo presencia: lo que está en el Excel a mano se toma como contado y lo que "
                              "no está, como descartado.")
    else:
        sin = m["_suma_m"].isna().sum()
        if sin:
            info["avisos"].append(f"{sin} filas con la columna de decisión vacía o ilegible: se toman como «no suma».")
        m["_suma_m"] = m["_suma_m"].fillna(False).astype(bool)
    if m["_importe_m"].isna().all():
        m["_importe_m"] = m["_total_manual"].where(m["_suma_m"], 0.0)
        info["avisos"].append("El Excel a mano no tiene importe deducible por factura: se compara contra su Total.")
    m["_importe_m"] = m["_importe_m"].fillna(0.0).astype(float).where(m["_suma_m"], 0.0)
    dup = m["_uuid"].duplicated().sum()
    if dup:
        info["avisos"].append(f"{dup} UUID repetidos en el Excel a mano: se sumaron sus importes.")
    info["modo"] = modo
    agg = {"_suma_m": "max", "_importe_m": "sum", "_total_manual": "first", "_hoja_manual": "first"}
    m["_iva_m"] = pd.to_numeric(m["_iva_m"], errors="coerce")
    agg["_iva_m"] = lambda s: s.sum(min_count=1)
    return m.groupby("_uuid", as_index=False).agg(agg), info


# ---------------------------------------------------------------------------
# Comparación
# ---------------------------------------------------------------------------
def comparar(sis: pd.DataFrame, man: pd.DataFrame, modo: str, tolerancia: float = 1.0) -> pd.DataFrame:
    t = sis.merge(man, on="_uuid", how="outer", indicator=True)
    en_sis, en_man = t["_merge"].ne("right_only"), t["_merge"].ne("left_only")
    t["_suma"] = t["_suma"].astype("boolean").fillna(False).astype(bool)
    # En modo presencia, lo que ella borró cuenta como «no suma»
    t["_suma_m"] = t["_suma_m"].astype("boolean").fillna(False).astype(bool)
    t["_importe"] = t["_importe"].fillna(0.0)
    t["_importe_m"] = t["_importe_m"].fillna(0.0)

    def tipo(r) -> str:
        if not r["_en_sis"]:
            return "Solo a mano" if r["_suma_m"] else "Solo a mano (no la contó)"
        if not r["_en_man"] and modo == "columna":
            return "Solo en el sistema"
        if r["_suma"] and not r["_suma_m"]:
            return "El sistema la cuenta y ella no"
        if r["_suma_m"] and not r["_suma"]:
            return "Ella la cuenta y el sistema no"
        if r["_suma"] and abs(r["_importe"] - r["_importe_m"]) > tolerancia:
            return "Importe distinto"
        return "Coinciden"

    t["_en_sis"], t["_en_man"] = en_sis, en_man
    t["Diferencia"] = t.apply(tipo, axis=1)
    t["Importe sistema"] = t["_importe"].round(2)
    t["Importe a mano"] = t["_importe_m"].round(2)
    t["Diferencia $"] = (t["_importe"] - t["_importe_m"]).round(2)
    t["Suma sistema"] = t["_suma"].map({True: "SI", False: "NO"}).where(t["_en_sis"], "—")
    t["Suma a mano"] = t["_suma_m"].map({True: "SI", False: "NO"})
    t["UUID"] = t["_uuid"]
    t["Decisión"] = ""
    t["Nota (regla o corrección)"] = ""
    orden = {"El sistema la cuenta y ella no": 0, "Ella la cuenta y el sistema no": 1, "Importe distinto": 2,
             "Solo a mano": 3, "Solo en el sistema": 4, "Solo a mano (no la contó)": 5, "Coinciden": 9}
    t["_orden"] = t["Diferencia"].map(orden)
    return t.sort_values(["_orden", "Diferencia $"], key=lambda s: s.abs() if s.name == "Diferencia $" else s,
                         ascending=[True, False]).reset_index(drop=True)


COLS_SALIDA = ["Diferencia", "UUID", "Origen", "Fecha Emision", "RFC Emisor", "Nombre Emisor", "Descripcion",
               "Forma Pago", "Metodo Pago", "Uso CFDI", "Total", "Suma sistema", "Importe sistema", "Suma a mano",
               "Importe a mano", "Diferencia $", "Clasificacion", "Regla Aplicada", "Motivo de Rechazo", "Alertas",
               "Decisión", "Nota (regla o corrección)"]


def resumen(t: pd.DataFrame, info: Dict[str, Any], tolerancia: float) -> List[Tuple[str, Any]]:
    cont = t["Diferencia"].value_counts()
    iva_m = t["_iva_m"].sum(min_count=1) if "_iva_m" in t else float("nan")
    filas = [
        ("Fecha de la comparación", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Cómo se leyó el Excel a mano", info["modo"]),
        ("Tolerancia por factura ($)", tolerancia),
        ("", ""),
        ("Facturas comparadas (UUID distintos)", int(len(t))),
        ("Coinciden", int(cont.get("Coinciden", 0))),
        ("El sistema la cuenta y ella no", int(cont.get("El sistema la cuenta y ella no", 0))),
        ("Ella la cuenta y el sistema no", int(cont.get("Ella la cuenta y el sistema no", 0))),
        ("Importe distinto", int(cont.get("Importe distinto", 0))),
        ("Solo a mano (el sistema no la tiene)", int(cont.get("Solo a mano", 0) + cont.get("Solo a mano (no la contó)", 0))),
        ("Solo en el sistema (no está en su Excel)", int(cont.get("Solo en el sistema", 0))),
        ("", ""),
        ("Total deducible según el sistema", round(float(t["_importe"].sum()), 2)),
        ("Total deducible a mano", round(float(t["_importe_m"].sum()), 2)),
        ("Diferencia de totales", round(float(t["_importe"].sum() - t["_importe_m"].sum()), 2)),
        ("IVA acreditable según el sistema", round(float(t["_iva"].fillna(0).sum()), 2)),
        ("IVA acreditable a mano", "no viene en su Excel" if pd.isna(iva_m) else round(float(iva_m), 2)),
        ("", ""),
        ("Coincidencia por factura (%)", round(100 * cont.get("Coinciden", 0) / max(len(t), 1), 1)),
    ]
    for h in info["hojas"]:
        filas.append((f"Hoja leída: {h['hoja']}", f"{h['filas']} filas; decisión: {h['columna_decision'] or '—'}; "
                                                  f"importe: {h['columna_importe'] or '—'}; IVA: {h['columna_iva'] or '—'}"))
    for a in info["avisos"]:
        filas.append(("Aviso", a))
    filas += [("", ""), ("Cómo usar la hoja «Diferencias»",
                         "En «Decisión» elige: Error del sistema (se corrige), Regla nueva (se agrega al sistema y a "
                         "plantillas/reglas_contadora.csv), Error a mano, Correcto así o Revisar.")]
    return filas


def exportar(t: pd.DataFrame, filas_resumen, ruta: str) -> str:
    cols = [c for c in COLS_SALIDA if c in t.columns]
    hojas = {
        "Diferencias": t[~t["Diferencia"].isin(["Coinciden", "Solo a mano (no la contó)"])],
        "Solo en el sistema": t[t["Diferencia"] == "Solo en el sistema"],
        "Solo a mano": t[t["Diferencia"].str.startswith("Solo a mano")],
        "Coinciden": t[t["Diferencia"] == "Coinciden"],
    }
    with pd.ExcelWriter(ruta, engine="openpyxl") as w:
        pd.DataFrame(filas_resumen, columns=["Concepto", "Valor"]).to_excel(w, sheet_name="Resumen", index=False)
        for nombre, d in hojas.items():
            d[cols].to_excel(w, sheet_name=nombre, index=False)
    _formato(ruta, len(hojas["Diferencias"]), cols)
    return ruta


def _formato(ruta: str, n_dif: int, cols: List[str]) -> None:
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = load_workbook(ruta)
    for hoja in wb.worksheets:
        for c in hoja[1]:
            c.font = Font(bold=True, color="FFFFFFFF")
            c.fill = PatternFill("solid", fgColor="FF1F3864")
        for col in hoja.columns:
            largo = max((len(str(c.value)) for c in col if c.value is not None), default=8)
            hoja.column_dimensions[col[0].column_letter].width = min(max(10, largo + 2), 60)
        hoja.freeze_panes = "A2"
    d = wb["Diferencias"]
    if n_dif and "Decisión" in cols:
        letra = d.cell(row=1, column=cols.index("Decisión") + 1).column_letter
        dv = DataValidation(type="list", formula1='"' + ",".join(DECISIONES) + '"', allow_blank=True)
        d.add_data_validation(dv)
        dv.add(f"{letra}2:{letra}{n_dif + 1}")
        for r in range(2, n_dif + 2):
            d[f"{letra}{r}"].fill = PatternFill("solid", fgColor="FFFFF2CC")
    wb.save(ruta)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compara el resultado del sistema contra el Excel hecho a mano.")
    ap.add_argument("--manual", nargs="+", required=True, help="Excel(s) que la contadora hizo a mano")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--sistema", help="Excel depurado que generó el sistema")
    g.add_argument("--entradas", nargs="+", help="XML, ZIP, carpetas o Excel crudos para procesar ahora")
    ap.add_argument("--modo", choices=["auto", "columna", "presencia"], default="auto")
    ap.add_argument("--tolerancia", type=float, default=1.0, help="diferencia en pesos que se ignora por factura")
    ap.add_argument("--salida", default=None)
    a = ap.parse_args(argv)
    cfg = P.cargar_config()
    sis = leer_sistema(a.sistema, a.entradas, cfg)
    man, info = leer_manual(a.manual, cfg, a.modo)
    t = comparar(sis, man, info["modo"], a.tolerancia)
    filas = resumen(t, info, a.tolerancia)
    salida = a.salida or os.path.join("trabajo", f"comparacion_{datetime.now():%Y%m%d_%H%M}.xlsx")
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    exportar(t, filas, salida)
    for k, v in filas[:19]:
        if k:
            print(f"{k}: {v}")
    print(f"\nComparación guardada en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
