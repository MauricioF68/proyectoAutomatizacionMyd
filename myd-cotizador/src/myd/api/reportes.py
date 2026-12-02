"""Reportería de gestión: qué llegó, qué se aprobó, qué se rechazó, cuánto se cotizó y se ganó, y en cuánto tiempo."""
from __future__ import annotations

import io
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal

from .. import bandeja, registro

GANADAS = ("aceptada", "agendada")
RESPONDIDAS = ("enviada", "aceptada", "agendada", "vencida")


def _periodo(f: str, agrupar: str) -> str:
    d = date.fromisoformat(f[:10])
    if agrupar == "mes":
        return d.strftime("%Y-%m")
    if agrupar == "semana":
        a, s, _ = d.isocalendar()
        return f"{a}-S{s:02d}"
    return d.isoformat()


def _horas_respuesta(tenant_id: str, numero: str) -> float | None:
    ev = registro.eventos(tenant_id, numero)
    ini = next((e["fecha"] for e in reversed(ev) if e["evento"] == "cotizacion_borrador"), None)
    fin = next((e["fecha"] for e in reversed(ev) if e["evento"] == "estado_enviada"), None)
    if not ini or not fin:
        return None
    return round((datetime.fromisoformat(fin) - datetime.fromisoformat(ini)).total_seconds() / 3600, 2)


def generar(tenant_id: str, desde: str | None = None, hasta: str | None = None, agrupar: str = "dia") -> dict:
    cots = [c for c in registro.listar(tenant_id) if (not desde or c["fecha"] >= desde) and (not hasta or c["fecha"] <= hasta)]
    por_estado = Counter(c["estado"] for c in cots)
    monto = lambda cs: float(sum((Decimal(c["totales"]["total"]) for c in cs if c.get("totales")), Decimal("0")))  # noqa: E731
    respondidas = [c for c in cots if c["estado"] in RESPONDIDAS]
    ganadas = [c for c in cots if c["estado"] in GANADAS]
    horas = [h for c in respondidas if (h := _horas_respuesta(tenant_id, c["numero"])) is not None]
    serie: dict[str, Counter] = defaultdict(Counter)
    for c in cots:
        p = _periodo(c["fecha"], agrupar)
        serie[p]["recibidas"] += 1
        serie[p]["enviadas"] += c["estado"] in RESPONDIDAS
        serie[p]["ganadas"] += c["estado"] in GANADAS
        serie[p]["rechazadas"] += c["estado"] == "rechazada"
        serie[p]["escaladas"] += c["estado"] == "escalada"
    por_cliente: dict[str, dict] = defaultdict(lambda: {"cotizaciones": 0, "ganadas": 0, "monto_cotizado": 0.0, "monto_ganado": 0.0})
    por_servicio: Counter = Counter()
    for c in cots:
        k = c.get("empresa") or "Sin nombre"
        por_cliente[k]["cotizaciones"] += 1
        tot = float(c["totales"]["total"]) if c.get("totales") else 0.0
        por_cliente[k]["monto_cotizado"] += tot
        if c["estado"] in GANADAS:
            por_cliente[k]["ganadas"] += 1
            por_cliente[k]["monto_ganado"] += tot
        for linea in c.get("lineas", []):
            if linea.get("tipo", "servicio") == "servicio":
                por_servicio[linea["nombre"]] += int(linea["cantidad"])
    correos = bandeja.listar(tenant_id, limite=10000)
    return {
        "periodo": {"desde": desde, "hasta": hasta, "agrupar": agrupar},
        "totales": {
            "recibidas": len(cots), "pendientes": por_estado["borrador"], "enviadas": len(respondidas),
            "ganadas": len(ganadas), "rechazadas": por_estado["rechazada"], "escaladas": por_estado["escalada"],
            "tasa_aceptacion": round(100 * len(ganadas) / len(respondidas), 1) if respondidas else None,
            "monto_cotizado": round(monto(respondidas), 2), "monto_ganado": round(monto(ganadas), 2),
            "horas_respuesta_media": round(sum(horas) / len(horas), 2) if horas else None,
            "correos_recibidos": len(correos), "correos_no_relacionados": sum(m["tipo"] == "no_relacionado" for m in correos),
            "correos_dudosos": sum(m["estado"] == "pendiente_revision" for m in correos),
        },
        "por_estado": dict(por_estado),
        "serie": [{"periodo": p, **v} for p, v in sorted(serie.items())],
        "por_cliente": sorted(({"cliente": k, **v} for k, v in por_cliente.items()), key=lambda x: -x["monto_cotizado"]),
        "por_servicio": [{"servicio": k, "unidades": v} for k, v in por_servicio.most_common()],
        "cotizaciones": [{"numero": c["numero"], "fecha": c["fecha"], "empresa": c.get("empresa"), "estado": c["estado"],
                          "decision": c.get("decision"), "total": c["totales"]["total"] if c.get("totales") else None,
                          "canal": c.get("canal"), "remitente": c.get("remitente")} for c in cots],
    }


def excel(rep: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hojas = [("Resumen", [{"indicador": k, "valor": v} for k, v in rep["totales"].items()]),
             ("Cotizaciones", rep["cotizaciones"]), ("Por periodo", rep["serie"]),
             ("Por cliente", rep["por_cliente"]), ("Por servicio", rep["por_servicio"])]
    for i, (nombre, filas) in enumerate(hojas):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = nombre
        if not filas:
            ws.append(["Sin datos en el periodo"])
            continue
        cab = list(filas[0].keys())
        ws.append(cab)
        for c in ws[1]:
            c.font = Font(bold=True)
        for f in filas:
            ws.append([f.get(k) for k in cab])
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(48, max(12, *(len(str(c.value or "")) + 2 for c in col)))
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()
