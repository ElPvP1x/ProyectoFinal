"""Prueba de comparar_manual.py con CFDI y un «Excel a mano» SINTETICOS. Uso: python pruebas/prueba_comparar_manual.py"""
import os, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from openpyxl import Workbook

import comparar_manual as C
import procesador_cfdi as P


def cfdi(idn, emisor, receptor, subtotal, forma="03", desc="Servicio", clave="80101500"):
    """CFDI 4.0 de mentira (RFC ficticios)."""
    iva = round(subtotal * 0.16, 2)
    u = idn.upper().replace("_", "0").ljust(36, "0")[:36]
    xml = f'''<?xml version="1.0" encoding="utf-8"?>
<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" xmlns:tfd="http://www.sat.gob.mx/TimbreFiscalDigital"
 Version="4.0" TipoDeComprobante="I" Fecha="2026-08-10T10:00:00" FormaPago="{forma}" MetodoPago="PUE"
 SubTotal="{subtotal}" Total="{round(subtotal + iva, 2)}" Moneda="MXN" LugarExpedicion="28000">
 <cfdi:Emisor Rfc="{emisor}" Nombre="Proveedor" RegimenFiscal="601"/>
 <cfdi:Receptor Rfc="{receptor}" Nombre="Cliente" DomicilioFiscalReceptor="28000" RegimenFiscalReceptor="601" UsoCFDI="G03"/>
 <cfdi:Conceptos><cfdi:Concepto ClaveProdServ="{clave}" Cantidad="1" ClaveUnidad="E48" Descripcion="{desc}" ValorUnitario="{subtotal}" Importe="{subtotal}"/></cfdi:Conceptos>
 <cfdi:Impuestos TotalImpuestosTrasladados="{iva}"><cfdi:Traslados><cfdi:Traslado Impuesto="002" Importe="{iva}" TipoFactor="Tasa" TasaOCuota="0.160000"/></cfdi:Traslados></cfdi:Impuestos>
 <cfdi:Complemento><tfd:TimbreFiscalDigital UUID="{u}"/></cfdi:Complemento>
</cfdi:Comprobante>'''
    return u, xml, u

CLIENTE, PROV = "AAA010101AAA", "CCC010101CC2"
tmp = tempfile.mkdtemp(prefix="comparar_")
fallos = []


def check(cond, msg):
    print(("OK   " if cond else "FALLA") + " " + msg)
    if not cond:
        fallos.append(msg)


# --- Lo que entrega el SAT (XML) -------------------------------------------------
casos = {
    "igual": dict(subtotal=1000, desc="Servicio de consultoria fiscal"),
    "sis_si_ella_no": dict(subtotal=800, desc="Papeleria de oficina"),
    "ella_si_sis_no": dict(subtotal=3000, forma="01", desc="Compra de material"),        # efectivo > $2,000
    "importe": dict(subtotal=1000, forma="04", desc="Consumo en restaurante", clave="90101501"),  # 8.5 %
    "ninguno": dict(subtotal=500, desc="Boletos de cine", clave="90151802"),             # lista negra
}
uuids, carpeta = {}, os.path.join(tmp, "recibidos")
os.makedirs(carpeta)
for nombre, kw in casos.items():
    u, xml, _ = cfdi(nombre, emisor=PROV, receptor=CLIENTE, **kw)
    uuids[nombre] = u
    with open(os.path.join(carpeta, f"{nombre}.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
SOLO_MANO = "F" * 36

cfg = P.cargar_config()
cfg.update(rfc_contribuyente=CLIENTE, verificar_estatus_sat=False, ejercicio_fiscal=2026)
sis = C.leer_sistema(None, [carpeta], cfg)
check(len(sis) == 5, f"el sistema procesó los 5 CFDI ({len(sis)})")
total = {r: round(1000 * 1.16, 2) for r in ["igual"]}


def excel_a_mano(ruta, con_columna=True):
    wb = Workbook()
    h = wb.active
    h.append(["Reporte de gastos agosto (hecho a mano)"])     # basura arriba, como los reales
    h.append([])
    enc = ["Folio Fiscal", "RFC Emisor", "Fecha Emision", "Descripcion", "Total"]
    h.append(enc + (["Deducible", "Importe deducible", "IVA acreditable"] if con_columna else []))
    filas = [
        (uuids["igual"], 1160.0, "SI", 1160.0, 160.0),
        (uuids["sis_si_ella_no"], 928.0, "NO", 0, 0),
        (uuids["ella_si_sis_no"], 3480.0, "SI", 3480.0, 480.0),
        (uuids["importe"], 1160.0, "SI", 1160.0, 160.0),          # ella dedujo todo, el sistema 8.5 %
        (uuids["ninguno"], 580.0, "NO", 0, 0),
        (SOLO_MANO, 2320.0, "SI", 2320.0, 320.0),
    ]
    for u, tot, ded, imp, iva in filas:
        if not con_columna and ded == "NO":
            continue                                             # depurar a mano = borrar la fila
        base = [u, PROV, "2026-08-10", "x", tot]
        h.append(base + ([ded, imp, iva] if con_columna else []))
    wb.save(ruta)


# --- Modo columna ----------------------------------------------------------------
ruta = os.path.join(tmp, "a_mano.xlsx")
excel_a_mano(ruta, True)
man, info = C.leer_manual([ruta], cfg)
check(info["modo"] == "columna", f"detecta la columna «Deducible» (modo {info['modo']})")
t = C.comparar(sis, man, info["modo"]).set_index("UUID")
esperado = {"igual": "Coinciden", "sis_si_ella_no": "El sistema la cuenta y ella no",
            "ella_si_sis_no": "Ella la cuenta y el sistema no", "importe": "Importe distinto", "ninguno": "Coinciden"}
for nombre, dif in esperado.items():
    got = t.loc[uuids[nombre], "Diferencia"]
    check(got == dif, f"{nombre}: {got}")
check(t.loc[SOLO_MANO, "Diferencia"] == "Solo a mano", "la factura que el sistema no tiene sale como «Solo a mano»")
check(str(t.loc[uuids["ella_si_sis_no"], "Motivo de Rechazo"]) not in ("", "nan"),
      "en «Ella la cuenta y el sistema no» se ve el motivo del sistema")

salida = os.path.join(tmp, "comparacion.xlsx")
C.exportar(t.reset_index(), C.resumen(t.reset_index(), info, 1.0), salida)
hojas = pd.read_excel(salida, sheet_name=None)
check(set(hojas) == {"Resumen", "Diferencias", "Solo en el sistema", "Solo a mano", "Coinciden"}, "hojas del reporte")
check(len(hojas["Diferencias"]) == 4, f"4 diferencias para decidir ({len(hojas['Diferencias'])})")
check("Decisión" in hojas["Diferencias"].columns, "columna «Decisión» para anotar")

# --- Modo presencia (ella borró lo que no cuenta) --------------------------------
ruta2 = os.path.join(tmp, "a_mano_sin_columna.xlsx")
excel_a_mano(ruta2, False)
man2, info2 = C.leer_manual([ruta2], cfg)
check(info2["modo"] == "presencia", f"sin columna de decisión usa presencia ({info2['modo']})")
t2 = C.comparar(sis, man2, info2["modo"]).set_index("UUID")
check(t2.loc[uuids["sis_si_ella_no"], "Diferencia"] == "El sistema la cuenta y ella no",
      "la fila que ella borró y el sistema cuenta es diferencia")
check(t2.loc[uuids["ninguno"], "Diferencia"] == "Coinciden", "la fila que ninguno cuenta coincide")

# --- Desde la línea de comandos con el Excel depurado del sistema -----------------
df, tot, _ = P.procesar_archivos([carpeta], cfg)
dep = os.path.join(tmp, "depurado.xlsx")
P.exportar_excel(df, tot, dep)
codigo = C.main(["--manual", ruta, "--sistema", dep, "--salida", os.path.join(tmp, "cli.xlsx")])
check(codigo == 0 and os.path.exists(os.path.join(tmp, "cli.xlsx")), "CLI con --sistema (Excel depurado)")

shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{'TODO BIEN' if not fallos else f'{len(fallos)} FALLAS'}")
sys.exit(1 if fallos else 0)
