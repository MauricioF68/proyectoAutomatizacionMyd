"""Reportería de gestión: solo lectura sobre el registro, siempre filtrada por tenant (invariante 11).

Toda suma de montos se hace aquí con Decimal (invariante 2); la interfaz solo muestra los resultados.

Definiciones (las mismas que se explican en docs/sdd/iteracion-3/01_interfaz.md):
- recibidas: eventos `solicitud_recibida` del rango (incluye escaladas, incompletas y duplicadas sin número).
- aprobadas: cotizaciones que llegaron a enviada, aceptada o agendada.
- tasa de aprobación: aprobadas / (aprobadas + rechazadas); las pendientes y escaladas no cuentan.
"""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from decimal import Decimal

from . import registro

APROBADAS = ("enviada", "aceptada", "agendada")
CENTAVO = Decimal("0.01")


def _total(c: dict) -> Decimal:
    return Decimal(str((c.get("totales") or {}).get("total", "0")))


def _en_rango(fecha: str, desde: str | None, hasta: str | None) -> bool:
    dia = fecha[:10]
    return (not desde or dia >= desde) and (not hasta or dia <= hasta)


def _dinero(x: Decimal) -> str:
    return str(x.quantize(CENTAVO))


def cotizaciones_rango(tenant_id: str, desde: str | None = None, hasta: str | None = None) -> list[dict]:
    return [c for c in registro.listar(tenant_id) if _en_rango(c["fecha"], desde, hasta)]


def resumen(tenant_id: str, desde: str | None = None, hasta: str | None = None) -> dict:
    """Indicadores del rango [desde, hasta] (fechas ISO 'AAAA-MM-DD', ambos opcionales)."""
    cots = cotizaciones_rango(tenant_id, desde, hasta)
    recibidas = [e for e in registro.eventos(tenant_id, limite=100_000)
                 if e["evento"] == "solicitud_recibida" and _en_rango(e["fecha"], desde, hasta)]
    por_resultado = Counter(e["detalle"].get("resultado") for e in recibidas)
    por_canal = Counter(e["detalle"].get("canal") for e in recibidas)
    estados = Counter(c["estado"] for c in cots)

    aprobadas = [c for c in cots if c["estado"] in APROBADAS]
    n_apr, n_rech = len(aprobadas), estados["rechazada"]
    monto_cotizado = sum((_total(c) for c in cots), Decimal("0"))
    monto_aprobado = sum((_total(c) for c in aprobadas), Decimal("0"))

    meses: dict[str, dict] = defaultdict(lambda: {"recibidas": 0, "cotizadas": 0, "aprobadas": 0, "rechazadas": 0,
                                                  "monto_aprobado": Decimal("0")})
    for e in recibidas:
        meses[e["fecha"][:7]]["recibidas"] += 1
    for c in cots:
        m = meses[c["fecha"][:7]]
        m["cotizadas"] += 1
        if c["estado"] in APROBADAS:
            m["aprobadas"] += 1
            m["monto_aprobado"] += _total(c)
        elif c["estado"] == "rechazada":
            m["rechazadas"] += 1

    clientes: dict[str, dict] = defaultdict(lambda: {"cotizaciones": 0, "aprobadas": 0, "monto_aprobado": Decimal("0")})
    paquetes: dict[str, dict] = defaultdict(lambda: {"nombre": "", "unidades": 0, "veces": 0})
    for c in cots:
        cl = clientes[c.get("empresa") or "(sin nombre)"]
        cl["cotizaciones"] += 1
        if c["estado"] in APROBADAS:
            cl["aprobadas"] += 1
            cl["monto_aprobado"] += _total(c)
        for linea in c.get("lineas", []):
            p = paquetes[linea["id"]]
            p["nombre"] = linea["nombre"]
            p["unidades"] += int(linea.get("cantidad", 1))
            p["veces"] += 1

    tipo_revision = Counter("Revisión completa" if c.get("decision") == "BORRADOR_REVISION" else "Revisión rápida"
                            for c in cots if c.get("decision") in ("BORRADOR_REVISION", "BORRADOR_RAPIDO"))

    return {
        "rango": {"desde": desde, "hasta": hasta},
        "kpis": {
            "recibidas": len(recibidas),
            "cotizadas": len(cots),
            "aprobadas": n_apr,
            "rechazadas": n_rech,
            "pendientes": estados["borrador"],
            "escaladas": por_resultado["escalada"] + estados["escalada"],
            "datos_incompletos": por_resultado["datos_incompletos"],
            "duplicadas": por_resultado["duplicado"],
            "tasa_aprobacion": round(100 * n_apr / (n_apr + n_rech), 1) if (n_apr + n_rech) else None,
            "monto_cotizado": _dinero(monto_cotizado),
            "monto_aprobado": _dinero(monto_aprobado),
            "ticket_promedio": _dinero(monto_aprobado / n_apr) if n_apr else "0.00",
        },
        "embudo": [
            {"etapa": "Recibidas", "cantidad": len(recibidas)},
            {"etapa": "Cotizadas", "cantidad": len(cots)},
            {"etapa": "Aprobadas", "cantidad": n_apr},
            {"etapa": "Aceptadas", "cantidad": estados["aceptada"] + estados["agendada"]},
            {"etapa": "Agendadas", "cantidad": estados["agendada"]},
        ],
        "estados": dict(estados),
        "canales": dict(por_canal),
        "tipo_revision": dict(tipo_revision),
        "por_mes": [{"mes": k, **{c: (_dinero(v) if isinstance(v, Decimal) else v) for c, v in d.items()}}
                    for k, d in sorted(meses.items())],
        "top_clientes": sorted(({"empresa": k, **d, "monto_aprobado": _dinero(d["monto_aprobado"])} for k, d in clientes.items()),
                               key=lambda x: Decimal(x["monto_aprobado"]), reverse=True)[:10],
        "top_paquetes": sorted(({"id": k, **d} for k, d in paquetes.items()), key=lambda x: x["unidades"], reverse=True)[:10],
    }


def exportar_csv(tenant_id: str, desde: str | None = None, hasta: str | None = None) -> str:
    """CSV (separador ';' para que Excel en español lo abra bien) con una fila por cotización."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["numero", "fecha", "estado", "empresa", "ruc", "decision", "subtotal_usd", "igv_usd", "total_usd", "motivo"])
    for c in sorted(cotizaciones_rango(tenant_id, desde, hasta), key=lambda c: c["numero"]):
        t = c.get("totales") or {}
        w.writerow([c["numero"], c["fecha"], c["estado"], c.get("empresa"), c.get("ruc"), c.get("decision"),
                    t.get("subtotal"), t.get("igv"), t.get("total"), c.get("motivo")])
    return buf.getvalue()
