"""Las bases por tasa (16 %, 8 %, 0 %, exento) se leen del XML, no se adivinan. Uso: python pruebas/prueba_bases_por_tasa.py"""
import os, sys
from xml.etree import ElementTree as ET
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import lector_xml as L

fallas = []
def espera(n, c, d=""):
    print(("OK   " if c else "FALLA"), f"{n:<58}", d)
    if not c: fallas.append(n)

def impuestos(traslados):
    xml = ('<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4"><cfdi:Impuestos TotalImpuestosTrasladados="0"><cfdi:Traslados>'
           + traslados + '</cfdi:Traslados></cfdi:Impuestos></cfdi:Comprobante>')
    return L._impuestos(ET.fromstring(xml))

d = impuestos('<cfdi:Traslado Base="100.00" Impuesto="002" TipoFactor="Tasa" TasaOCuota="0.160000" Importe="16.00"/>'
              '<cfdi:Traslado Base="50.00" Impuesto="002" TipoFactor="Tasa" TasaOCuota="0.000000" Importe="0.00"/>'
              '<cfdi:Traslado Base="30.00" Impuesto="002" TipoFactor="Exento"/>')
espera("base 16 %", d["Base 16"] == 100.0 and d["IVA"] == 16.0, str(d))
espera("base tasa 0 %", d["Base 0"] == 50.0)
espera("base exenta", d["Base Exento"] == 30.0)
d = impuestos('<cfdi:Traslado Base="200.00" Impuesto="002" TipoFactor="Tasa" TasaOCuota="0.080000" Importe="16.00"/>')
espera("base 8 % con su IVA, sin mezclarla en la de 16", d["Base 8"] == 200.0 and d["Base 16"] == 0 and d["IVA Tasa 8"] == 16.0)
d = impuestos('<cfdi:Traslado Impuesto="002" TipoFactor="Tasa" TasaOCuota="0.160000" Importe="16.00"/>')
espera("sin atributo Base no se inventa nada", d["Base 16"] == 0 and d["IVA"] == 16.0)
def pago(traslados):
    xml = ('<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" xmlns:pago20="http://www.sat.gob.mx/Pagos20"><cfdi:Complemento><pago20:Pagos>'
           '<pago20:Pago Monto="500.00" FormaDePagoP="03"><pago20:ImpuestosP><pago20:TrasladosP>' + traslados +
           '</pago20:TrasladosP></pago20:ImpuestosP></pago20:Pago></pago20:Pagos></cfdi:Complemento></cfdi:Comprobante>')
    return L._complemento_pagos(ET.fromstring(xml), {})
d = pago('<pago20:TrasladoP BaseP="100.00" ImpuestoP="002" TipoFactorP="Tasa" TasaOCuotaP="0.160000" ImporteP="16.00"/>'
         '<pago20:TrasladoP BaseP="330.00" ImpuestoP="002" TipoFactorP="Exento"/>'
         '<pago20:TrasladoP BaseP="70.00" ImpuestoP="002" TipoFactorP="Tasa" TasaOCuotaP="0.000000" ImporteP="0.00"/>')
espera("pagos: base 16 % con su IVA", d["Base 16"] == 100.0 and d["IVA"] == 16.0, str(d)[:80])
espera("pagos: exento y tasa 0 %", d["Base Exento"] == 330.0 and d["Base 0"] == 70.0)
xml = ('<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" xmlns:pago20="http://www.sat.gob.mx/Pagos20"><cfdi:Complemento><pago20:Pagos>'
       '<pago20:Pago Monto="500.00"><pago20:DoctoRelacionado IdDocumento="AAAA" ImpPagado="500.00" EquivalenciaDR="1" ObjetoImpDR="01"/>'
       '</pago20:Pago></pago20:Pagos></cfdi:Complemento></cfdi:Comprobante>')
espera("pagos: documento no objeto de IVA", L._complemento_pagos(ET.fromstring(xml), {})["Base No Objeto"] == 500.0)
import pandas as pd, procesador_cfdi as P
def fila(rfc, tipo, total, clas=""):
    return {"Origen": "RECIBIDAS", "RFC Emisor": rfc, "Nombre Emisor": "PROV " + rfc, "Tipo Comprobante": tipo,
            "Total": total, "Clasificacion": clas}
ev = P.egresos_vs_ingresos(pd.DataFrame([fila("AAA", "I", 1000), fila("AAA", "E", 1500), fila("BBB", "I", 1000),
                                         fila("BBB", "E", 200), fila("CCC", "I", 500), fila("DDD", "E", 300, "Cancelado")]))
por = {p["rfc"]: p for p in ev}
espera("egresos mayores a ingresos se marca", por["AAA"]["mayor"] and por["AAA"]["diferencia"] == -500.0)
espera("egresos menores: normal", not por["BBB"]["mayor"])
espera("sin egresos no entra, ni los cancelados", "CCC" not in por and "DDD" not in por)
espera("los mayores van primero", ev[0]["rfc"] == "AAA")
print("\nFALLAS:", fallas if fallas else "ninguna")
sys.exit(1 if fallas else 0)
