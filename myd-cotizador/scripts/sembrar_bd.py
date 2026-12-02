"""Carga (o recarga) la base de datos de cotización de un tenant desde data/semilla/catalogo_myd.json.

Uso:
  python scripts/sembrar_bd.py                       # tenant por defecto, solo si está vacío
  python scripts/sembrar_bd.py --tenant otra-empresa --reemplazar
  python scripts/sembrar_bd.py --semilla data/semilla/mis_precios_reales.json --reemplazar
"""
import argparse
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

from myd import catalogo, config  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--tenant", default=config.TENANT_POR_DEFECTO)
ap.add_argument("--semilla", type=pathlib.Path, default=catalogo.SEMILLA)
ap.add_argument("--reemplazar", action="store_true", help="Borra el catálogo actual del tenant antes de cargar")
a = ap.parse_args()
n = catalogo.sembrar(a.tenant, a.semilla, reemplazar=a.reemplazar)
print(f"Catálogo de {a.tenant}: {n} tarifas cargadas en {config.db_path()}")
