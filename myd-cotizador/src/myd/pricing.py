"""Motor de precios. Aritmética SOLO en código determinista (Decimal), nunca en el modelo (invariante 2).

Fórmula (docs/sdd/iteracion-3/03_especificacion.md):
  servicios = Σ tarifa × cantidad
  subtotal  = servicios + recargos (% sobre servicios) − descuento (% con tope) + traslado
  total     = subtotal + IGV
Cada recargo, descuento y traslado es una línea visible de la cotización, para que el cliente
y el aprobador vean de dónde sale cada monto.
"""
from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import catalogo, config
from .contratos import Linea, Totales

D2 = Decimal("0.01")


def _d(v: Any) -> Decimal:
    return Decimal(str(v))


def _r(v: Decimal) -> Decimal:
    return v.quantize(D2, ROUND_HALF_UP)


def cargar_catalogo(tenant_id: str | None = None) -> dict:
    return catalogo.cargar(tenant_id)


def cargar_condiciones(tenant_id: str | None = None) -> dict:
    """Datos de la empresa para el PDF + reglas del catálogo (umbral, validez) del tenant."""
    cond = json.loads((config.DATA / "condiciones.json").read_text(encoding="utf-8"))
    reglas = catalogo.cargar(tenant_id)["reglas"]
    cond["umbral_monto_admin_usd"] = float(reglas.get("umbral_revision_usd", cond.get("umbral_monto_admin_usd", 2500)))
    cond["validez_dias"] = int(reglas.get("validez_dias", cond.get("validez_dias", 15)))
    return cond


def buscar_paquete(item: dict, cat: dict) -> dict | None:
    """Tarifa para un ítem: mismo equipo y servicio, y el rango de potencia que corresponde (o tarifa única '*')."""
    rango = catalogo.rango_de(item["equipo"], item.get("potencia"), cat)
    candidatas = [p for p in cat["paquetes"] if p["equipo"] == item["equipo"] and p["servicio"] == item["servicio"]]
    unica = [p for p in candidatas if p["rango"] in (None, "*")]
    if unica:
        return unica[0]
    return next((p for p in candidatas if p["rango"] == rango), None) if rango else None


def armar_lineas(items: list[dict], paquetes: list[dict]) -> list[dict[str, Any]]:
    """Une cada ítem pedido con su tarifa, respetando la cantidad."""
    lineas = []
    for item, p in zip(items, paquetes, strict=True):
        linea = Linea(id=p["id"], nombre=p["nombre"], incluye=p["incluye"], cantidad=item.get("cantidad", 1),
                      precio_lista=_d(p["precio_lista"]), precio_venta=_d(p["precio_lista"]), costo=_d(p.get("costo", 0)))
        lineas.append(linea.model_dump(mode="json"))
    return lineas


def contexto_comercial(ext: dict, cat: dict, cliente: dict | None) -> dict:
    """Qué recargos, descuentos y traslado aplican. Se guarda en el estado para recalcular tras un ajuste."""
    texto = (ext.get("_texto") or "").lower()
    recargos = []
    for r in cat["recargos"]:
        por_bandera = (r["codigo"] == "URGENCIA" and ext.get("urgente")) or (r["codigo"] == "FUERA_HORARIO" and ext.get("fuera_horario"))
        if por_bandera or any(p in texto for p in r["palabras"]):
            recargos.append({"codigo": r["codigo"], "nombre": r["nombre"], "porcentaje": r["porcentaje"]})
    unidades = sum(int(i.get("cantidad", 1)) for i in ext.get("items", []))
    descuentos = []
    for d in cat["descuentos"]:
        if d["condicion"] == "volumen":
            if unidades >= d["min_unidades"] and (d["max_unidades"] is None or unidades <= d["max_unidades"]):
                descuentos.append({"codigo": d["codigo"], "nombre": d["nombre"], "porcentaje": d["porcentaje"]})
        elif d["condicion"] == "cliente_frecuente" and cliente and int(cliente.get("aceptadas") or 0) >= 3:
            descuentos.append({"codigo": d["codigo"], "nombre": d["nombre"], "porcentaje": d["porcentaje"]})
    z = catalogo.zona(ext.get("ciudad"), cat)
    return {"recargos": recargos, "descuentos": descuentos, "unidades": unidades,
            "ciudad": ext.get("ciudad"), "zona": z, "fuera_de_cobertura": bool(z and not z["cobertura"]),
            "ciudad_desconocida": bool(ext.get("ciudad") and z is None),
            "descuento_maximo": cat["reglas"].get("descuento_maximo", "0.15"),
            "margen_minimo": cat["reglas"].get("margen_minimo", "0.25"),
            "cliente": cliente["razon_social"] if cliente else None}


def componer(lineas_servicio: list[dict], ctx: dict) -> list[dict]:
    """Agrega a las líneas de servicio las de recargo, descuento y traslado (montos calculados aquí)."""
    base = sum((_d(l["precio_venta"]) * int(l["cantidad"]) for l in lineas_servicio), Decimal("0"))
    extra: list[dict] = []
    recargo_total = Decimal("0")
    for r in ctx.get("recargos", []):
        monto = _r(base * _d(r["porcentaje"]))
        recargo_total += monto
        extra.append(_aux(f"REC-{r['codigo']}", f"{r['nombre'].upper()} ({_d(r['porcentaje']) * 100:.0f} %)", monto, "recargo"))
    pct = min(sum((_d(d["porcentaje"]) for d in ctx.get("descuentos", [])), Decimal("0")), _d(ctx.get("descuento_maximo", "0.15")))
    if pct > 0:
        nombres = " + ".join(d["nombre"].lower() for d in ctx["descuentos"])
        extra.append(_aux("DESC", f"DESCUENTO {pct * 100:.0f} % ({nombres})", -_r((base + recargo_total) * pct), "descuento"))
    z = ctx.get("zona")
    if z and _d(z["traslado_usd"]) > 0:
        extra.append(_aux("TRASLADO", f"TRASLADO Y VIÁTICOS A {z['ciudad'].upper()} ({z['distancia_km']:.0f} KM)",
                          _d(z["traslado_usd"]), "traslado"))
    return [*lineas_servicio, *extra]


def _aux(ident: str, nombre: str, monto: Decimal, tipo: str) -> dict:
    return {"id": ident, "nombre": nombre, "incluye": [], "cantidad": 1, "precio_lista": f"{monto:.2f}",
            "precio_venta": f"{monto:.2f}", "costo": "0.00", "tipo": tipo}


def solo_servicios(lineas: list[dict]) -> list[dict]:
    return [l for l in lineas if l.get("tipo", "servicio") == "servicio"]


def calcular(lineas: list[dict], igv: float) -> dict[str, Decimal]:
    """lineas: [{precio_venta, cantidad, ...}] -> {subtotal, igv, total} en Decimal."""
    sub = _r(sum((_d(l["precio_venta"]) * int(l["cantidad"]) for l in lineas), Decimal("0")))
    imp = _r(sub * _d(igv))
    t = Totales(subtotal=sub, igv=imp, total=sub + imp)
    return {"subtotal": t.subtotal, "igv": t.igv, "total": t.total}


def margen(lineas: list[dict]) -> Decimal | None:
    """(venta − costo) / venta, sin contar el traslado (que es reembolso de gastos)."""
    venta = sum((_d(l["precio_venta"]) * int(l["cantidad"]) for l in lineas if l.get("tipo", "servicio") != "traslado"), Decimal("0"))
    costo = sum((_d(l.get("costo") or 0) * int(l["cantidad"]) for l in solo_servicios(lineas)), Decimal("0"))
    if venta <= 0 or costo <= 0:
        return None
    return ((venta - costo) / venta).quantize(Decimal("0.0001"))


def totales_texto(t: dict[str, Decimal]) -> dict[str, str]:
    """El estado del grafo guarda montos como texto para serializar sin perder precisión."""
    return {k: f"{Decimal(v):.2f}" for k, v in t.items()}


def alertas_precio(lineas: list[dict], margen_minimo: str | float | None = None) -> list[str]:
    """Invariante 5: precio distinto del de lista -> alerta. Margen bajo el mínimo -> alerta. Ambas llevan a revisión."""
    alertas = [f"{l['id']}: precio de venta {_d(l['precio_venta']):.2f} difiere de lista {_d(l['precio_lista']):.2f}"
               for l in lineas if l.get("tipo", "servicio") == "servicio" and _d(l["precio_venta"]) != _d(l["precio_lista"])]
    if margen_minimo is not None:
        m = margen(lineas)
        if m is not None and m < _d(margen_minimo):
            alertas.append(f"Margen {m * 100:.1f} % por debajo del mínimo de {_d(margen_minimo) * 100:.0f} %")
    return alertas
