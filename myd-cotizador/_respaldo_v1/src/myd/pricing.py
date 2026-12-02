"""Aritmética SOLO en código determinista (Decimal). Nunca en el LLM."""
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
D2 = Decimal("0.01")


def cargar_catalogo() -> dict:
    return json.loads((DATA / "catalogo.json").read_text(encoding="utf-8"))


def cargar_condiciones() -> dict:
    return json.loads((DATA / "condiciones.json").read_text(encoding="utf-8"))


def buscar_paquete(item: dict, catalogo: dict) -> dict | None:
    for p in catalogo["paquetes"]:
        if p["equipo"] != item["equipo"] or p["servicio"] != item["servicio"]:
            continue
        if p["potencia"] in ("*", item.get("potencia")):
            return p
    return None


def calcular(lineas: list[dict], igv: float) -> dict:
    """lineas: [{id, nombre, cantidad, precio_lista, precio_venta}] -> totales."""
    sub = sum(Decimal(str(l["precio_venta"])) * l["cantidad"] for l in lineas)
    sub = sub.quantize(D2, ROUND_HALF_UP)
    imp = (sub * Decimal(str(igv))).quantize(D2, ROUND_HALF_UP)
    return {"subtotal": sub, "igv": imp, "total": sub + imp}


def alertas_precio(lineas: list[dict]) -> list[str]:
    """Regla de validación: precio de venta distinto del de lista -> revisión humana."""
    return [f"{l['id']}: precio de venta {l['precio_venta']} difiere de lista {l['precio_lista']}"
            for l in lineas if Decimal(str(l["precio_venta"])) != Decimal(str(l["precio_lista"]))]
