# -*- coding: utf-8 -*-
"""
cierre_mensual.py — Cierre del mes en un solo paso (modo semiautomático).

La contadora abre la bóveda con su frase maestra una sola vez y pulsa «Procesar el mes».
Mientras la app siga abierta, el sistema hace solo, para cada contribuyente de la bóveda:

  1. SOLICITAR al SAT los recibidos y emitidos del mes (y la Metadata de recibidos, para
     saber cuáles se cancelaron). Si ya había una solicitud igual vigente, la reutiliza:
     el SAT rechaza las repetidas.
  2. VERIFICAR cada rato, con esperas cada vez más largas, hasta que el SAT termine.
  3. DESCARGAR los paquetes ZIP.
  4. PROCESAR todo con el auditor y guardar el Excel depurado en cierres/<mes>/<RFC>_<mes>.xlsx.

Al terminar cierra la bóveda (si se pidió). La frase maestra nunca se guarda: la bóveda se
queda abierta solo en memoria mientras dura el cierre.

Si la app se cierra a la mitad, al volver a pulsar «Procesar el mes» se retoman las mismas
solicitudes (están en descargas/solicitudes.json); no se piden otra vez.
"""
from __future__ import annotations

import calendar
import json
import os
import threading
import time
import traceback
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Optional

from boveda import BovedaError
from descarga_sat import DescargaError

TERMINALES_SAT = {"Rechazada", "Error", "Vencida"}
ESPERAS_SEG = (5, 10, 15, 20, 30)             # empieza a los 5 s y se queda cada 30 s (consultar es gratis)
MAX_HORAS = 12
INTENTOS_RED = 3                               # una caída de internet/DNS no debe perder la solicitud
ESPERA_RED_SEG = 20
_MARCAS_RED = ("NameResolutionError", "getaddrinfo", "Max retries exceeded", "Connection aborted",
               "ConnectionReset", "timed out", "Timeout", "ConnectionError", "Temporary failure")


def _es_falla_de_red(texto: str) -> bool:
    return any(m.lower() in texto.lower() for m in _MARCAS_RED)


def rango_del_mes(mes: str, hoy: Optional[date] = None) -> tuple[date, date]:
    """'2026-10' -> (2026-10-01, 2026-10-31). El mes en curso llega hasta hoy (el SAT no acepta fechas futuras)."""
    try:
        anio, m = (int(x) for x in mes.split("-"))
        desde = date(anio, m, 1)
    except (ValueError, TypeError):
        raise ValueError("El mes debe tener la forma AAAA-MM.")
    hoy = hoy or date.today()
    if desde > hoy:
        raise ValueError("Ese mes todavía no empieza.")
    hasta = date(anio, m, calendar.monthrange(anio, m)[1])
    return desde, min(hasta, hoy)


class CierreMensual:
    def __init__(self, descarga, boveda, carpeta_salida: str,
                 cargar_config: Callable[[], Dict[str, Any]],
                 procesar: Callable, exportar: Callable,
                 esperas=ESPERAS_SEG, max_horas: float = MAX_HORAS, dormir: Callable[[float], None] = time.sleep):
        self.descarga, self.boveda = descarga, boveda
        self.carpeta = carpeta_salida
        self.cargar_config, self.procesar, self.exportar = cargar_config, procesar, exportar
        self.esperas, self.max_horas, self.dormir = tuple(esperas), max_horas, dormir
        self._hilo: Optional[threading.Thread] = None
        self._cancelar = threading.Event()
        self._lock = threading.RLock()
        self.estado: Dict[str, Any] = self._leer_estado()

    # ---- estado (sin secretos; se guarda para verlo después de recargar) ----
    def _ruta_estado(self) -> str:
        return os.path.join(self.carpeta, "ultimo_cierre.json")

    def _leer_estado(self) -> Dict[str, Any]:
        try:
            with open(self._ruta_estado(), encoding="utf-8") as fh:
                e = json.load(fh)
            if e.get("fase") not in ("terminado", "cancelado", "error"):
                e["fase"], e["en_curso"] = "interrumpido", False
                e.setdefault("eventos", []).append({"hora": _ahora(), "texto": "La app se cerró antes de terminar. "
                                                    "Pulsa «Procesar el mes» para retomarlo."})
            return e
        except (OSError, ValueError):
            return {"fase": "sin cierres", "en_curso": False}

    def _guardar_estado(self) -> None:
        os.makedirs(self.carpeta, exist_ok=True)
        tmp = self._ruta_estado() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.estado, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, self._ruta_estado())

    def _evento(self, texto: str) -> None:
        with self._lock:
            self.estado.setdefault("eventos", []).append({"hora": _ahora(), "texto": texto})
            self.estado["eventos"] = self.estado["eventos"][-200:]
            self._guardar_estado()

    def ver(self) -> Dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self.estado))

    @property
    def en_curso(self) -> bool:
        return self._hilo is not None and self._hilo.is_alive()

    # ---- control ------------------------------------------------------------
    def iniciar(self, mes: str, rfcs: Optional[List[str]] = None, tipos=("recibidos", "emitidos"),
                metadata: bool = True, verificar_estatus: bool = False, cerrar_boveda: bool = True,
                en_hilo: bool = True) -> Dict[str, Any]:
        if self.en_curso:
            raise ValueError("Ya hay un cierre en curso. Espera a que termine o cancélalo.")
        desde, hasta = rango_del_mes(mes)
        try:
            disponibles = [c["rfc"] for c in self.boveda.listar()]
        except BovedaError as exc:
            raise ValueError(str(exc)) from exc
        rfcs = [r.strip().upper() for r in (rfcs or disponibles) if r.strip()]
        faltan = [r for r in rfcs if r not in disponibles]
        if faltan:
            raise ValueError(f"No están en la bóveda: {', '.join(faltan)}")
        if not rfcs:
            raise ValueError("La bóveda no tiene contribuyentes.")
        tipos = [t for t in tipos if t in ("recibidos", "emitidos")] or ["recibidos"]
        tareas = []
        for rfc in rfcs:
            for tipo in tipos:
                tareas.append(_tarea(rfc, tipo, "CFDI"))
                if metadata and tipo == "recibidos":
                    tareas.append(_tarea(rfc, tipo, "Metadata"))
        with self._lock:
            self.estado = {"mes": mes, "desde": desde.isoformat(), "hasta": hasta.isoformat(), "rfcs": rfcs,
                           "tipos": tipos, "metadata": metadata, "verificar_estatus": verificar_estatus,
                           "cerrar_boveda": cerrar_boveda, "fase": "solicitando", "en_curso": True,
                           "inicio": _ahora(), "fin": None, "tareas": tareas, "resultados": {}, "eventos": []}
            self._guardar_estado()
        self._cancelar.clear()
        if en_hilo:
            self._hilo = threading.Thread(target=self._correr, name="cierre-mensual", daemon=True)
            self._hilo.start()
        else:
            self._correr()
        return self.ver()

    def cancelar(self) -> None:
        self._cancelar.set()

    # ---- el trabajo -----------------------------------------------------------
    def _correr(self) -> None:
        e = self.estado
        try:
            self.boveda.retener()               # que no se cierre por inactividad a la mitad
        except BovedaError as exc:
            self._terminar("error", f"No se pudo usar la bóveda: {exc}")
            return
        try:
            self._evento(f"Cierre de {e['mes']} para {len(e['rfcs'])} contribuyente(s): "
                         f"{len(e['tareas'])} solicitudes al SAT.")
            self._solicitar_todo()
            self._esperar_y_descargar(solo_xml=True)      # el Metadata (el más lento) no hace esperar al Excel
            if self._cancelar.is_set():
                self._terminar("cancelado", "Cierre cancelado. Las solicitudes quedan registradas para retomarlo.")
                return
            self._procesar_todo()
            meta = [t for t in e["tareas"] if t["fase"] == "esperando" and t["formato"] == "Metadata"]
            if meta:
                with self._lock:
                    e["fase"] = "esperando canceladas"
                self._evento("Excel entregado con los XML. Falta el Metadata del SAT (facturas canceladas): "
                             "cuando llegue, el Excel se actualiza solo. Puedes descargar el Excel mientras tanto.")
                self._esperar_y_descargar()
                if any(t["fase"] == "descargado" for t in meta):
                    self._procesar_todo()
                    self._evento("Excel actualizado con las facturas canceladas del Metadata.")
            pend = [t for t in e["tareas"] if t["fase"] == "esperando"]
            self._terminar("terminado", "Cierre terminado." + (f" {len(pend)} solicitud(es) siguen en el SAT: "
                                                                "vuelve a pulsar «Procesar el mes» más tarde." if pend else ""))
        except BovedaError as exc:
            self._terminar("error", f"La bóveda se cerró o falló: {exc}")
        except Exception as exc:  # noqa: BLE001 - se muestra al usuario y se deja el detalle en consola
            traceback.print_exc()
            self._terminar("error", f"Error inesperado: {type(exc).__name__}: {exc}")
        finally:
            self.boveda.soltar()
            if e.get("cerrar_boveda"):
                self.boveda.bloquear()
                self._evento("Bóveda cerrada.")

    def _terminar(self, fase: str, texto: str) -> None:
        with self._lock:
            self.estado.update(fase=fase, en_curso=False, fin=_ahora())
        self._evento(texto)

    def _guardar_tarea(self) -> None:
        with self._lock:
            self._guardar_estado()

    def _solicitar_todo(self) -> None:
        e = self.estado
        desde, hasta = date.fromisoformat(e["desde"]), date.fromisoformat(e["hasta"])
        previas = self.descarga.listar()
        for t in e["tareas"]:
            if self._cancelar.is_set():
                return
            igual = [p for p in previas if p["rfc"] == t["rfc"] and p["tipo"] == t["tipo"]
                     and p["formato"] == t["formato"] and p["desde"] == e["desde"] and p["hasta"] == e["hasta"]
                     and p["estado"] not in TERMINALES_SAT]
            if igual:
                p = igual[0]
                t.update(id=p["id"], estado_sat=p["estado"], fase="descargado" if p.get("archivos") else "esperando",
                         archivos=len(p.get("archivos") or []))
                self._evento(f"{_nombre(t)}: se reutiliza la solicitud {p['id']} ({p['estado']}).")
            else:
                for intento in range(1, INTENTOS_RED + 1):
                    try:
                        p = self.descarga.solicitar(t["rfc"], desde, hasta, t["tipo"], t["formato"],
                                                    "Vigente" if (t["tipo"], t["formato"]) == ("recibidos", "CFDI") else None)
                        t.update(id=p["id"], estado_sat=p["estado"], fase="esperando", mensaje="")
                        self._evento(f"{_nombre(t)}: solicitud {p['id']} aceptada.")
                        break
                    except DescargaError as exc:
                        sin = "5004" in str(exc)
                        if _es_falla_de_red(str(exc)) and intento < INTENTOS_RED and not self._cancelar.is_set():
                            self._evento(f"{_nombre(t)}: falló la conexión con el SAT (intento {intento} de "
                                         f"{INTENTOS_RED}); se reintenta en unos segundos.")
                            self._esperar(ESPERA_RED_SEG * intento)
                            continue
                        if _es_falla_de_red(str(exc)):
                            exc = f"{exc} — Fue un problema de conexión, no del SAT: vuelve a pulsar «Procesar el mes»."
                        t.update(fase="sin cfdi" if sin else "error", mensaje=str(exc))
                        self._evento(f"{_nombre(t)}: {'el SAT no tiene CFDI en ese mes' if sin else exc}")
                        break
            self._guardar_tarea()
        with self._lock:
            self.estado["fase"] = "esperando al SAT"

    def _esperar_y_descargar(self, solo_xml: bool = False) -> None:
        """Consulta al SAT hasta que terminen las solicitudes. Con solo_xml se detiene en cuanto los XML están
        (el Metadata se sigue consultando, pero ya no se espera por él)."""
        e, inicio, ronda = self.estado, time.monotonic(), 0
        while True:
            pend = [t for t in e["tareas"] if t["fase"] == "esperando"]
            if not pend or self._cancelar.is_set():
                return
            if solo_xml and not [t for t in pend if t["formato"] == "CFDI"]:
                return
            for t in pend:
                if self._cancelar.is_set():
                    return
                try:
                    p = self.descarga.verificar(t["id"])
                except DescargaError as exc:
                    t["mensaje"] = str(exc)               # error al consultar: se reintenta en la siguiente ronda
                    self._evento(f"{_nombre(t)}: no se pudo verificar ({exc}); se reintenta.")
                    continue
                t["estado_sat"], t["numero_cfdis"] = p["estado"], p.get("numero_cfdis")
                if p["estado"] == "Terminada":
                    if not p.get("paquetes"):
                        t["fase"] = "sin cfdi"
                        self._evento(f"{_nombre(t)}: terminada sin CFDI.")
                    else:
                        try:
                            p = self.descarga.descargar(t["id"])
                            t.update(fase="descargado", archivos=len(p["archivos"]))
                            self._evento(f"{_nombre(t)}: {p.get('numero_cfdis') or '?'} CFDI en "
                                         f"{len(p['archivos'])} paquete(s) descargados.")
                        except DescargaError as exc:
                            t["mensaje"] = str(exc)
                            self._evento(f"{_nombre(t)}: falló la descarga ({exc}); se reintenta.")
                elif p["estado"] in TERMINALES_SAT:
                    t.update(fase="error", mensaje=p.get("mensaje") or p["estado"])
                    self._evento(f"{_nombre(t)}: el SAT la marcó como {p['estado']}.")
                self._guardar_tarea()
            if not [t for t in e["tareas"] if t["fase"] == "esperando"]:
                return
            if time.monotonic() - inicio > self.max_horas * 3600:
                self._evento(f"Pasaron {self.max_horas} h y el SAT no termina algunas solicitudes; se procesa lo que hay.")
                return
            espera = self.esperas[min(ronda, len(self.esperas) - 1)]
            ronda += 1
            with self._lock:
                self.estado["proxima_verificacion"] = datetime.fromtimestamp(time.time() + espera).isoformat(timespec="seconds")
            self._esperar(espera)

    def _esperar(self, segundos: float) -> None:
        """Duerme en pedazos para poder cancelar sin esperar los 15 minutos completos."""
        fin = time.monotonic() + segundos
        while not self._cancelar.is_set() and time.monotonic() < fin:
            self.dormir(min(5.0, max(0.0, fin - time.monotonic())))
            if self.dormir is not time.sleep:     # en pruebas no se espera de verdad
                return

    def _procesar_todo(self) -> None:
        e = self.estado
        with self._lock:
            e["fase"] = "procesando"
        cfg_base = self.cargar_config()
        carpeta_mes = os.path.join(self.carpeta, e["mes"])
        os.makedirs(carpeta_mes, exist_ok=True)
        for rfc in e["rfcs"]:
            ids = [t["id"] for t in e["tareas"] if t["rfc"] == rfc and t["fase"] == "descargado"]
            if not ids:
                e["resultados"][rfc] = {"estado": "sin archivos", "texto": "No hay paquetes descargados de este mes."}
                continue
            try:
                rutas = self.descarga.rutas_zip(ids)
            except DescargaError as exc:
                e["resultados"][rfc] = {"estado": "sin archivos", "texto": str(exc)}
                continue
            cfg = dict(cfg_base)
            cfg["rfc_contribuyente"] = rfc
            cfg["ejercicio_fiscal"] = int(e["mes"][:4])
            if e.get("verificar_estatus"):
                cfg["verificar_estatus_sat"] = True
            df, tot, _ = self.procesar(rutas, cfg)
            if df.empty:
                e["resultados"][rfc] = {"estado": "vacío", "texto": "Los paquetes no traían CFDI legibles."}
                continue
            ruta = os.path.join(carpeta_mes, f"{rfc}_{e['mes']}.xlsx")
            self.exportar(df, tot, ruta)
            falta_meta = any(t["rfc"] == rfc and t["formato"] == "Metadata" and t["fase"] == "esperando" for t in e["tareas"])
            e["resultados"][rfc] = {
                "estado": "listo", "excel": ruta, "canceladas_pendientes": falta_meta, "cfdi": int(len(df)),
                "total_deducible": round(float(tot.get("total_deducible", 0) or 0), 2),
                "ingresos": round(float(tot.get("total_ingresos", 0) or 0), 2),
                "iva_acreditable": round(float(tot.get("iva_acreditable", 0) or 0), 2),
                "alertas": int(df["Alertas"].fillna("").astype(str).str.len().gt(0).sum()) if "Alertas" in df else 0,
                "no_suman": int((~df["_Suma"]).sum()) if "_Suma" in df else 0}
            self._evento(f"{rfc}: Excel depurado listo ({len(df)} CFDI).")
            self._guardar_tarea()


def _tarea(rfc: str, tipo: str, formato: str) -> Dict[str, Any]:
    return {"rfc": rfc, "tipo": tipo, "formato": formato, "id": None, "fase": "por solicitar",
            "estado_sat": None, "numero_cfdis": None, "archivos": 0, "mensaje": ""}


def _nombre(t: Dict[str, Any]) -> str:
    return f"{t['rfc']} {t['tipo']} {'XML' if t['formato'] == 'CFDI' else 'Metadata'}"


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")
