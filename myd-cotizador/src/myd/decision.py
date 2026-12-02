"""Capa de decisión (arquitectura v2, S6): una probabilidad NUNCA otorga autorización.

La política determinista de decision/umbrales.py manda; toda salida al cliente pasa por HITL.
"""
from __future__ import annotations

from decision.umbrales import TAU_AUTO, TAU_REV

PEDIR_DATOS, ESCALAR, BORRADOR_RAPIDO, BORRADOR_REVISION = "PEDIR_DATOS", "ESCALAR", "BORRADOR_RAPIDO", "BORRADOR_REVISION"


def decidir(ext: dict, paquetes: list, monto_umbral: float, total: float | None = None,
            alertas: list | None = None, contexto: dict | None = None) -> tuple[str, str]:
    ctx = contexto or {}
    if ext["es_obra"]:
        return ESCALAR, "Obra o metrado: se escala al administrador sin calcular"
    if ctx.get("fuera_de_cobertura"):
        return ESCALAR, f"Ciudad fuera de la zona de cobertura: {ctx.get('ciudad')}"
    faltan = [c for c in ("empresa", "ruc") if not ext.get(c)]
    if not ext["items"]:
        faltan.append("equipo y servicio")
    if faltan:
        return PEDIR_DATOS, "Faltan: " + ", ".join(faltan)
    if any(p is None for p in paquetes):
        return ESCALAR, "Equipo o potencia fuera del catálogo estándar"
    p = ext["confianza"]
    if p < TAU_REV:
        return ESCALAR, f"Confianza {p:.2f} menor que {TAU_REV}"
    motivos = []
    if p < TAU_AUTO:
        motivos.append(f"confianza {p:.2f} menor que {TAU_AUTO}")
    if total is not None and total > monto_umbral:
        motivos.append(f"total USD {total:,.2f} mayor que el umbral de USD {monto_umbral:,.0f}")
    if alertas:
        motivos.append("alerta de precio")
    if ext.get("observaciones"):
        motivos.append("observaciones del extractor")
    if ctx.get("recargos"):
        motivos.append("recargo por " + ", ".join(r["codigo"].lower().replace("_", " ") for r in ctx["recargos"]))
    if ctx.get("zona") and float(ctx["zona"]["traslado_usd"]) > 0:
        motivos.append(f"traslado a {ctx['zona']['ciudad']}")
    if ctx.get("ciudad_desconocida"):
        motivos.append(f"ciudad sin tarifa de traslado: {ctx.get('ciudad')}")
    if motivos:
        return BORRADOR_REVISION, "Revisión completa: " + "; ".join(motivos)
    return BORRADOR_RAPIDO, "Borrador listo; igual requiere aprobación humana antes de enviar"
