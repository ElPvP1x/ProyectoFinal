"""Auditoría funcional del Sistema Contable con XML sintéticos (sin credenciales ni consultas al SAT).
Reproduce los casos de docs/calidad/auditoria-sistema-e4.md. Uso: python calidad/auditoria_xml.py"""
import os
import re
import sys
import tempfile
import warnings
import zipfile

import openpyxl

warnings.filterwarnings("ignore")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RAIZ, "sistema_contable"), os.path.join(RAIZ, "sistema_contable", "pruebas")]
import procesador_cfdi as P  # noqa: E402  (requiere sys.path con sistema_contable)
from utiles_prueba import cfdi_xml  # noqa: E402

RFC, PROV = "AAA010101AAA", "BBB020202BBB"
tmp = tempfile.mkdtemp(prefix="auditoria_")


def zipa(nombre, archivos):
    ruta = os.path.join(tmp, nombre)
    with zipfile.ZipFile(ruta, "w") as z:
        for n, c in archivos.items():
            z.writestr(n, c)
    return ruta


def correr(ruta, **extra):
    c = P.cargar_config()
    c.update(dict(usar_perfiles=False, convertir_a_mxn=False, rfc_contribuyente=RFC, ejercicio_fiscal=2026), **extra)
    return P.procesar_archivos([ruta], c)


def caso(clave, titulo, ruta, esperado, **extra):
    df, tot, diag = correr(ruta, **extra)
    avisos = [a for d in diag for a in d.get("avisos", [])]
    real = round(float(tot.get("total_deducible", 0) or 0), 2)
    estado = "OK" if abs(real - esperado) < 0.01 else "HALLAZGO"
    alertas = " | ".join(str(a) for a in df.get("Alertas", []) if str(a).strip())[:90] if len(df) else ""
    print(f"{estado:9} {clave} {titulo}: deducible {real:,.2f} (esperado {esperado:,.2f}), filas {len(df)}"
          + (f", alertas: {alertas}" if alertas else ", sin alerta"))
    return df, tot, avisos


U1, U2 = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
base = cfdi_xml(U1, PROV, RFC, 1000.00)
otro = cfdi_xml(U2, PROV, RFC, 500.00)
sin_uuid = re.sub(r'<tfd:TimbreFiscalDigital UUID="[^"]*"/>', "<tfd:TimbreFiscalDigital/>", base)

caso("A", "original + copia + XML mal formado", zipa("a.zip", {"1.xml": base, "2.xml": base, "mal.xml": "<cfdi:Comprobante"}), 1160)
caso("B", "factura sin UUID", zipa("b.zip", {"1.xml": sin_uuid, "2.xml": otro}), 580)
efectivo = cfdi_xml("33333333-3333-3333-3333-333333333333", PROV, RFC, 2500, forma="01")
caso("C", "efectivo de 2,500 (regla 1)", zipa("c.zip", {"1.xml": efectivo}), 0)
ajeno = cfdi_xml("44444444-4444-4444-4444-444444444444", PROV, "CCC030303CCC", 800)
caso("D", "receptor distinto del contribuyente", zipa("d.zip", {"1.xml": ajeno, "2.xml": otro}), 580)
viejo = cfdi_xml("55555555-5555-5555-5555-555555555555", PROV, RFC, 700, fecha="2024-03-01T10:00:00")
caso("E", "fecha fuera del ejercicio", zipa("e.zip", {"1.xml": viejo}), 0)
descuadre = base.replace('Total="1160.0"', 'Total="9999.0"')
caso("F", "Total que no cuadra con subtotal + IVA", zipa("f.zip", {"1.xml": descuadre, "2.xml": otro}), 1740)
usd = cfdi_xml("66666666-6666-6666-6666-666666666666", PROV, RFC, 100).replace('Moneda="MXN"', 'Moneda="USD" TipoCambio="18.50"')
caso("G", "100 USD a tipo de cambio 18.50", zipa("g.zip", {"1.xml": usd}), 2146, convertir_a_mxn=True)
xxe = ('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///C:/Windows/win.ini">]>'
       + base.split("?>", 1)[1].replace('Descripcion="Servicio de consultoria fiscal"', 'Descripcion="&e;"'))
caso("H", "entidad externa XML (XXE)", zipa("h.zip", {"1.xml": xxe}), 0)
caso("I", "ZIP con ruta ../ (zip-slip)", zipa("i.zip", {"../../evil.xml": base}), 1160)
iva_mal = (base.replace('Importe="160.0"', 'Importe="500.0"')
           .replace('TotalImpuestosTrasladados="160.0"', 'TotalImpuestosTrasladados="500.0"'))
df, tot, _ = caso("M", "IVA declarado 500 sobre subtotal 1000", zipa("m.zip", {"1.xml": iva_mal}), 1160)
print(f"          M  IVA acreditable reportado: {tot.get('iva_acreditable'):,.2f} (16 % del subtotal sería 160.00)")
caso("L", "UUID con formato inválido", zipa("l.zip", {"1.xml": base.replace(U1, "NO-ES-UN-UUID")}), 0)
mismo = cfdi_xml("abcdefab-1111-1111-1111-111111111111", PROV, RFC, 1000)
mayus = mismo.replace("abcdefab", "ABCDEFAB")
caso("K", "mismo UUID en minúsculas y mayúsculas", zipa("k.zip", {"1.xml": mismo, "2.xml": mayus}), 1160)
ruta = P.exportar_excel(*correr(zipa("j.zip", {"1.xml": base}))[:2], os.path.join(tmp, "salida.xlsx"))
cols = [c.value for c in next(openpyxl.load_workbook(ruta, read_only=True)["Detalle Completo"].iter_rows(max_row=1))]
print(f"{'OK' if 'Archivo XML' in cols else 'HALLAZGO':9} J columna «Archivo XML» en Detalle Completo: {'Archivo XML' in cols}")
