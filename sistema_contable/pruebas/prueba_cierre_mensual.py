"""
Prueba de cierre_mensual.py con un SAT SIMULADO y e.firma sinteticas: solicitar -> verificar -> descargar ->
procesar, sin repetir solicitudes, con la boveda retenida y cerrada al final. No contacta al SAT.
Uso: python pruebas/prueba_cierre_mensual.py
"""
import os, shutil, sys, tempfile, time
from datetime import date

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import boveda as B
import cierre_mensual as C
import descarga_sat as D
import procesador_cfdi as P
import prueba_descarga_sat_api as S
from utiles_prueba import e_firma_falsa

CLIENTE = S.CLIENTE
fallas = []
def espera(n, c, d=""):
    print(("OK   " if c else "FALLA"), f"{n:<58}", d)
    if not c: fallas.append(n)

carpeta = tempfile.mkdtemp(prefix="cierre_prueba_")
FRASE = "mi frase maestra muy larga 2026"


def armar(minutos=15):
    v = B.Boveda(os.path.join(carpeta, "boveda.enc"), minutos)
    if not v.existe():
        v.crear(FRASE)
    v.desbloquear(FRASE)
    if not v.listar():
        cer, key, pw = e_firma_falsa(rfc=CLIENTE)
        v.agregar(cer, key, pw)
    d = D.DescargaSAT(v, os.path.join(carpeta, "descargas"), api=S.SATSimulado)
    def cfg():
        c = P.cargar_config(); c.update(usar_perfiles=False, convertir_a_mxn=False); return c
    cierre = C.CierreMensual(d, v, os.path.join(carpeta, "cierres"), cfg, P.procesar_archivos, P.exportar_excel,
                             esperas=(0,), dormir=lambda s: None)
    return v, d, cierre

# ---- rango del mes ----
espera("rango de un mes cerrado", C.rango_del_mes("2026-02", date(2026, 11, 30)) == (date(2026, 2, 1), date(2026, 2, 28)))
espera("el mes en curso llega hasta hoy", C.rango_del_mes("2026-11", date(2026, 11, 20))[1] == date(2026, 11, 20))
try:
    C.rango_del_mes("2027-01", date(2026, 11, 30)); espera("mes futuro se rechaza", False)
except ValueError:
    espera("mes futuro se rechaza", True)

# ---- cierre completo: la boveda se cierra por inactividad a los 0.2 s, pero el cierre la retiene ----
v, d, cierre = armar(minutos=0.2 / 60)
S.SATSimulado.verificaciones = 0
n_sol = S.SATSimulado.n_solicitudes
cierre.iniciar("2026-08", en_hilo=False, metadata=True)
time.sleep(0.3)
e = cierre.ver()
espera("3 solicitudes: recibidos XML, recibidos Metadata y emitidos", len(e["tareas"]) == 3, str([t["formato"] for t in e["tareas"]]))
espera("todas descargadas", all(t["fase"] == "descargado" for t in e["tareas"]), str([t["fase"] for t in e["tareas"]]))
espera("se pidieron 3 solicitudes al SAT", S.SATSimulado.n_solicitudes - n_sol == 3)
r = e["resultados"].get(CLIENTE, {})
espera("Excel depurado del contribuyente", r.get("estado") == "listo" and os.path.isfile(r.get("excel", "")), str(r)[:120])
espera("el Excel queda en cierres/<mes>/<RFC>_<mes>.xlsx", r.get("excel", "").endswith(os.path.join("2026-08", f"{CLIENTE}_2026-08.xlsx")))
espera("el auditor sumo los CFDI (deducible > 0)", r.get("total_deducible", 0) > 0, str(r.get("total_deducible")))
espera("termino y la boveda quedo cerrada", e["fase"] == "terminado" and not v.abierta(), e["fase"])
espera("la bitacora del cierre no guarda secretos", "clave-de-prueba" not in str(e))

# ---- retomar el mismo mes: no se repiten solicitudes ----
v.desbloquear(FRASE)
n_sol = S.SATSimulado.n_solicitudes
cierre.iniciar("2026-08", en_hilo=False)
e2 = cierre.ver()
espera("al repetir el mes se reutilizan las solicitudes", S.SATSimulado.n_solicitudes == n_sol,
       f"{S.SATSimulado.n_solicitudes - n_sol} nuevas")
espera("y vuelve a entregar el Excel", e2["resultados"][CLIENTE]["estado"] == "listo")

# ---- el SAT rechaza las solicitudes ----
v.desbloquear(FRASE)
S.SATSimulado.rechazar_solicitud = True
cierre.iniciar("2026-07", en_hilo=False)
S.SATSimulado.rechazar_solicitud = False
e3 = cierre.ver()
espera("si el SAT rechaza, se marca error con el codigo", all(t["fase"] == "error" and "5002" in t["mensaje"] for t in e3["tareas"]))
espera("y no hay Excel de ese mes", e3["resultados"][CLIENTE]["estado"] == "sin archivos")

# ---- el Metadata lento no bloquea el Excel: sale con los XML y se actualiza cuando llega ----
v.desbloquear(FRASE)
visto = {"excel_con_metadata_pendiente": False, "veces": 0}
verificar_real = d.verificar
def verificar_lento(id_):
    p = verificar_real(id_)
    formato = next((x["formato"] for x in d.listar() if x["id"] == id_), "")
    if formato == "Metadata":
        visto["veces"] += 1
        if visto["veces"] < 3:
            if os.path.isfile(os.path.join(carpeta, "cierres", "2026-05", f"{CLIENTE}_2026-05.xlsx")):
                visto["excel_con_metadata_pendiente"] = True
            return {**p, "estado": "Aceptada", "paquetes": []}
    return p
d.verificar = verificar_lento
cierre.iniciar("2026-05", en_hilo=False, metadata=True)
d.verificar = verificar_real
e4 = cierre.ver()
espera("el Excel ya existia mientras el Metadata seguia pendiente", visto["excel_con_metadata_pendiente"], str(visto))
espera("al llegar el Metadata el cierre termina con todo descargado", e4["fase"] == "terminado" and all(t["fase"] == "descargado" for t in e4["tareas"]),
       str([t["fase"] for t in e4["tareas"]]))
espera("y hay Excel listo", e4["resultados"][CLIENTE]["estado"] == "listo")

# ---- sin boveda abierta no arranca ----
try:
    cierre.iniciar("2026-06", en_hilo=False); espera("con la boveda cerrada no arranca", False)
except ValueError as exc:
    espera("con la boveda cerrada no arranca", "cerrada" in str(exc).lower(), str(exc)[:60])

# ---- por la web, en segundo plano ----
import app as A
A.BOVEDA, A.DESCARGA, A.CIERRE = v, d, cierre
A.app.config["TESTING"] = True
cli, H = A.app.test_client(), {"X-Sistema": "1"}
espera("/cierre/estado sin cabecera: 403", cli.get("/cierre/estado").status_code == 403)
v.desbloquear(FRASE)
S.SATSimulado.verificaciones = 0
j = cli.post("/cierre/iniciar", json={"mes": "2026-09", "tipos": ["recibidos"], "metadata": False}, headers=H).get_json()
espera("/cierre/iniciar arranca en segundo plano", j["ok"], str(j.get("error", "")))
for _ in range(100):
    if not cli.get("/cierre/estado", headers=H).get_json()["en_curso"]:
        break
    time.sleep(0.1)
st = cli.get("/cierre/estado", headers=H).get_json()
espera("/cierre/estado: terminado", st["cierre"]["fase"] == "terminado", st["cierre"]["fase"])
x = cli.get(f"/cierre/excel/{CLIENTE}", headers=H)
espera("/cierre/excel entrega el Excel", x.status_code == 200 and x.data[:2] == b"PK")
espera("/cierre/excel de un RFC ajeno: 404", cli.get("/cierre/excel/ZZZ010101ZZZ", headers=H).status_code == 404)
import io, zipfile
z = cli.get("/cierre/zip", headers=H)
nombres = zipfile.ZipFile(io.BytesIO(z.data)).namelist() if z.status_code == 200 else []
espera("/cierre/zip junta los Excel en un ZIP", z.status_code == 200 and len(nombres) == 1
       and nombres[0].endswith(".xlsx"), str(nombres))
espera("/cierre/zip exige la cabecera de seguridad", cli.get("/cierre/zip").status_code == 403)
o = cli.get(f"/cierre/originales/{CLIENTE}", headers=H)
no = zipfile.ZipFile(io.BytesIO(o.data)).namelist() if o.status_code == 200 else []
espera("/cierre/originales entrega los ZIP del SAT sin depurar", o.status_code == 200 and len(no) >= 1, str(no))
espera("/cierre/originales exige la cabecera de seguridad", cli.get(f"/cierre/originales/{CLIENTE}").status_code == 403)

shutil.rmtree(carpeta, ignore_errors=True)
print("\nFALLAS:", fallas if fallas else "ninguna")
sys.exit(1 if fallas else 0)
