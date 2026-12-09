"""Cuenta los periodos (meses distintos) de la captura vigente de cada serie en datos/bronce.

E3: la captura vigente es la más reciente que cumple su contrato (capturas.elegir), la misma que
usa Plata. Antes se leía siempre la última y un JSON cortado detenía aquí todo el workflow.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plata  # noqa: E402

MINIMO = 36

ok = True
for ficha, df, descartadas in plata.capturas_tabulares():
    n = df["fecha"].dt.to_period("M").nunique()
    estado = "OK" if n >= MINIMO else "FALTAN"
    ok &= n >= MINIMO
    nota = f" (se descartaron {len(descartadas)} capturas dañadas)" if descartadas else ""
    print(f"{ficha['fuente']}/{ficha['serie']}: {n} periodos mensuales [{estado}]{nota}")
sys.exit(0 if ok else 1)
