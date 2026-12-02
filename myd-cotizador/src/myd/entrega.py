"""Entrega de la cotización aprobada: PDF + correo al cliente en el mismo hilo.

Se separa del grafo para poder reintentar un envío fallido sin volver a pedir la aprobación
(la aprobación ya quedó registrada como evento).
"""
from __future__ import annotations

from pathlib import Path

from . import config, registro
from .integraciones import get_correo
from .pdf import generar_pdf
from .pricing import cargar_condiciones
from .respuestas import FIRMA, texto_cotizacion


def enviar_cotizacion(tenant_id: str, numero: str, actor: str, feedback: str = "") -> dict:
    cot = registro.obtener(tenant_id, numero)
    if cot is None:
        raise ValueError(f"No existe la cotización {numero}")
    if cot["estado"] == "enviada":                      # idempotencia: no se reenvía
        return {"resultado": "enviada", "pdf": cot.get("pdf", ""), "mensaje": f"{numero} ya estaba enviada."}
    cond = cargar_condiciones(tenant_id)
    ruta = generar_pdf(numero, cot, cond, config.SALIDA / tenant_id / f"{numero}.pdf")
    destino = cot.get("remitente")
    id_envio = None
    if destino:
        try:
            id_envio = get_correo().enviar(destino, f"Cotización {numero} - MYD Controles Industriales",
                                           texto_cotizacion(numero, cot.get("empresa") or "", cot["totales"]["total"],
                                                            cond["validez_dias"]) + FIRMA,
                                           Path(ruta), cot.get("correo_ref"))
        except Exception as e:  # noqa: BLE001 - el fallo queda registrado y la cotización sigue aprobada, lista para reintentar
            registro.registrar_evento(tenant_id, numero, "envio_fallido", actor="sistema", error=f"{type(e).__name__}: {e}")
            return {"resultado": "error_envio", "pdf": str(ruta),
                    "mensaje": f"{numero} aprobada, pero el correo no salió ({type(e).__name__}). Reintenta desde la bandeja."}
    registro.cambiar_estado(tenant_id, numero, "enviada", actor=actor, pdf=str(ruta), aprobador=actor, feedback=feedback,
                            id_envio=id_envio, entrega="correo" if destino else "manual")
    msg = f"Cotización {numero} enviada a {destino}." if destino else f"Cotización {numero} aprobada; PDF listo para entrega manual."
    return {"resultado": "enviada", "pdf": str(ruta), "mensaje": msg}
