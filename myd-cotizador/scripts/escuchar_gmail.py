"""Lector de la bandeja de cotizaciones.

  python scripts/escuchar_gmail.py            # escucha avisos de Gmail (Pub/Sub) + respaldo cada 15 min
  python scripts/escuchar_gmail.py --una-vez  # procesa lo pendiente y termina (útil para probar)

Con MYD_CORREO=simulado lee salida/bandeja_entrada/ (sin red).
"""
import argparse
import logging
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]


from myd import bandeja, config  # noqa: E402
from myd.integraciones import get_correo  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
ap = argparse.ArgumentParser()
ap.add_argument("--una-vez", action="store_true")
ap.add_argument("--tenant", default=config.TENANT_POR_DEFECTO)
ap.add_argument("--respaldo-min", type=int, default=15)
a = ap.parse_args()

if a.una_vez or get_correo().nombre != "gmail":
    for r in bandeja.procesar_nuevos(a.tenant):
        print(r)
    sys.exit(0)

from myd.integraciones.avisos_gmail import escuchar  # noqa: E402
from myd.integraciones.google_auth import credenciales  # noqa: E402

escuchar(lambda: bandeja.procesar_nuevos(a.tenant), get_correo().svc, credenciales(), a.respaldo_min)
