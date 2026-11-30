"""
Prueba: el auditor no debe volver a procesar su propio Excel depurado (contaria cada factura varias veces),
y las etiquetas/cuentas del Resumen General deben verse bien en Excel.
"""
import io, os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import procesador_cfdi as P
from openpyxl import load_workbook
from utiles_prueba import cfdi_xml

CLIENTE, PROV = "AAA010101AAA", "CCC010101CC2"
fallas = []
def espera(n, c, d=""):
    print(("OK   " if c else "FALLA"), f"{n:<58}", d)
    if not c: fallas.append(n)

tmp = tempfile.mkdtemp()
try:
    rutas = []
    for i, monto in enumerate((1000, 2000, 3000)):
        r = os.path.join(tmp, f"f{i}.xml")
        with open(r, "w", encoding="utf-8") as fh:
            fh.write(cfdi_xml(f"{i:036d}".replace("0", "A"), PROV, CLIENTE, monto))
        rutas.append(r)
    cfg = P.cargar_config(); cfg["rfc_contribuyente"] = CLIENTE
    df, tot, _ = P.procesar_archivos(rutas, cfg)
    salida = os.path.join(tmp, "depurado.xlsx")
    P.exportar_excel(df, tot, salida)
    espera("el motor procesa los XML originales", len(df) == 3, f"{len(df)} CFDI")

    try:
        P.procesar_archivos([salida], cfg)
        espera("rechaza su propio Excel depurado", False, "no lanzo error")
    except P.ArchivoYaDepurado as e:
        espera("rechaza su propio Excel depurado", "ya es un reporte depurado" in str(e), str(e)[:60])

    try:   # mezclado con los XML originales tambien se rechaza (no se cuenta nada a medias)
        P.procesar_archivos(rutas + [salida], cfg)
        espera("tambien lo rechaza si va junto a los XML", False, "no lanzo error")
    except P.ArchivoYaDepurado:
        espera("tambien lo rechaza si va junto a los XML", True)

    # --- formato del Resumen General ---
    ws = load_workbook(salida)["Resumen General"]
    filas = {str(ws.cell(r, 1).value): ws.cell(r, 2) for r in range(1, ws.max_row + 1)}
    gran = [r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value).startswith("=== GRAN TOTAL")]
    espera("«=== GRAN TOTAL ===» es texto, no formula", bool(gran) and ws.cell(gran[0], 1).data_type == "s")
    espera("«Comprobantes procesados» no lleva signo de pesos", "$" not in filas["Comprobantes procesados"].number_format,
           filas["Comprobantes procesados"].number_format)
    espera("los importes si llevan signo de pesos", "$" in filas["TOTAL DEDUCIBLE (gastos + nomina + REP)"].number_format)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nFALLAS:", ", ".join(fallas) if fallas else "ninguna")
sys.exit(1 if fallas else 0)
