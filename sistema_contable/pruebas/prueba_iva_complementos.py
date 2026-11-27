"""
Prueba del IVA acreditable de los complementos de pago (REP) con un Excel SINTETICO
(RFC y montos inventados) con el formato del que exporta el programa del contador.
Uso: python pruebas/prueba_iva_complementos.py
"""
import os, sys, tempfile, warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl
import procesador_cfdi as P

CLIENTE, PROV = "AAA010101AAA", "CCC010101CC2"

FACTURAS = ["Poliza", "Estado SAT", "UUID", "TipoComprobante", "FechaEmisionXML", "RFC Emisor", "Nombre Emisor",
            "RFC Receptor", "Nombre Receptor", "UsoCFDI", "FormaDePago", "Metodo de Pago", "Conceptos",
            "SubTotal", "Total Trasladados", "Total", "Moneda", "Compras y gastos tasa 16%", "IVA 16 Importe",
            "IVA Cero Base"]
PAGOS = ["Poliza", "Estado SAT", "Fecha Emision", "UUID", "RFC Emisor", "Nombre Emisor", "RFC Receptor",
         "Nombre Receptor", "UsoCFDI", "FormaDePagoP", "MonedaP", "Monto", "IVA 16 Base", "IVA 16 Importe"]


def hoja(wb, nombre, cabecera, filas):
    ws = wb.create_sheet(nombre)
    ws.append(["CLIENTE SINTETICO"]); ws.append([nombre.upper()]); ws.append([])   # titulo, como el programa
    ws.append(cabecera)
    for f in filas:
        ws.append(f)


wb = openpyxl.Workbook(); wb.remove(wb.active)
hoja(wb, "Deducciones autorizadas", FACTURAS, [
    ["", "Vigente", "F0000001-0000-0000-0000-000000000001", "I - Ingreso", "2026-10-05T10:00:00", PROV, "Proveedor",
     CLIENTE, "Cliente", "G03 - Gastos en general", "03 - Transferencia electronica de fondos", "PUE",
     "Servicio", 1000, 160, 1160, "MXN", 1000, 160, None],
    # compra de tasa 0 y una nota de credito de tasa 0 (para el modo "restar")
    ["", "Vigente", "F0000002-0000-0000-0000-000000000002", "I - Ingreso", "2026-10-06T10:00:00", PROV, "Proveedor",
     CLIENTE, "Cliente", "G03 - Gastos en general", "03 - Transferencia electronica de fondos", "PUE",
     "Alimentos", 1000, 0, 1000, "MXN", None, 0, 1000],
    ["", "Vigente", "F0000003-0000-0000-0000-000000000003", "E - Egreso", "2026-10-07T10:00:00", PROV, "Proveedor",
     CLIENTE, "Cliente", "G02 - Devoluciones", "03 - Transferencia electronica de fondos", "PUE",
     "Devolucion", 300, 0, 300, "MXN", None, 0, 300]])
hoja(wb, "Complementos de pago", PAGOS, [
    ["", "Vigente", "2026-10-10T10:00:00", "A0000001-0000-0000-0000-000000000001", PROV, "Proveedor", CLIENTE,
     "Cliente", "CP01 - Pagos", "03 - Transferencia electronica de fondos", "MXN", 1160, 1000, 160],
    ["", "Vigente", "2026-10-11T10:00:00", "A0000002-0000-0000-0000-000000000002", PROV, "Proveedor", CLIENTE,
     "Cliente", "CP01 - Pagos", "01 - Efectivo", "MXN", 5800, 5000, 800]])
ruta = os.path.join(tempfile.mkdtemp(), "sintetico.xlsx")
wb.save(ruta)

fallas = []


def espera(nombre, condicion, detalle=""):
    print(("OK   " if condicion else "FALLA"), nombre, detalle)
    if not condicion:
        fallas.append(nombre)


def correr(flag, notas="excluir"):
    cfg = P.cargar_config()
    cfg["verificar_estatus_sat"] = False
    cfg["iva_acreditable_complementos_pago"] = flag
    cfg["notas_credito"] = notas
    return P.procesar_archivos([ruta], cfg)


df, tot, _ = correr(True)
pagos = df[df["Origen"] == "PAGOS"]
espera("lee_los_dos_pagos", len(pagos) == 2, f"{len(pagos)} filas en PAGOS")
espera("pago_transferencia_suma_iva", abs(pagos.iloc[0]["IVA Acreditable"] - 160) < 0.01, str(pagos.iloc[0]["IVA Acreditable"]))
espera("pago_efectivo_sobre_tope_no_acredita", pagos.iloc[1]["IVA Acreditable"] == 0 and pagos.iloc[1]["Clasificacion"] == "Rechazado",
       f"{pagos.iloc[1]['Clasificacion']} / {pagos.iloc[1]['IVA Acreditable']}")
espera("total_incluye_complementos", abs(tot["iva_acreditable"] - 320) < 0.01, f"IVA acreditable {tot['iva_acreditable']} (160 factura + 160 REP)")

_, tot2, _ = correr(False)
espera("interruptor_apagado_solo_facturas", abs(tot2["iva_acreditable"] - 160) < 0.01, f"IVA acreditable {tot2['iva_acreditable']}")

# Notas de credito: "excluir" no las toca; "restar" las descuenta de la base de su tasa.
_, t_exc, _ = correr(True, "excluir")
_, t_res, _ = correr(True, "restar")
espera("notas_excluir_no_resta", abs(t_exc["desglose_tasas"]["base_0"] - 1000) < 0.01,
       f"base tasa 0 = {t_exc['desglose_tasas']['base_0']} (compra 1000, nota informada)")
espera("notas_restar_descuenta", abs(t_res["desglose_tasas"]["base_0"] - 700) < 0.01,
       f"base tasa 0 = {t_res['desglose_tasas']['base_0']} (1000 - nota 300)")
espera("notas_restar_no_toca_iva", abs(t_res["iva_acreditable"] - 320) < 0.01, f"IVA acreditable {t_res['iva_acreditable']}")

print("\nFALLAS:", fallas if fallas else "ninguna")
sys.exit(1 if fallas else 0)
