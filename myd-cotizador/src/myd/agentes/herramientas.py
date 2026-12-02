"""Herramientas LangChain (@tool) sobre la fachada del sistema, para los agentes en proceso.

Ninguna herramienta aprueba, envía ni agenda: esas acciones las hace una persona en el panel
o con la confirmación en dos pasos del servidor MCP.
"""
from __future__ import annotations

from langchain_core.tools import tool

from .. import config, registro, servicio
from ..pricing import buscar_paquete as _buscar
from ..pricing import cargar_catalogo
from ..prompts import PLANTILLA_SOLICITUD

TENANT = config.TENANT_POR_DEFECTO


@tool
def buscar_paquete(equipo: str, servicio_tipo: str, potencia: str | None = None) -> dict:
    """Busca un paquete del catálogo (equipo: variador|tablero; servicio_tipo: preventivo|correctivo). SOLO LEE.
    NO usar para cotizar: para eso está solicitar_cotizacion. NO calcular totales con el resultado."""
    p = _buscar({"equipo": equipo.lower(), "servicio": servicio_tipo.lower(),
                 "potencia": (potencia or "").lower().replace(" ", "") or None}, cargar_catalogo())
    if p is None:
        return {"ok": False, "error": "Fuera de catálogo", "que_hacer": "No cotizar; escalar al administrador."}
    return {"ok": True, "id": p["id"], "nombre": p["nombre"], "precio_lista": p["precio_lista"]}


@tool
def solicitar_cotizacion(texto: str, canal: str = "correo") -> dict:
    """Procesa la solicitud del cliente y crea un BORRADOR pendiente de aprobación humana. MODIFICA EL REGISTRO.
    Usar una vez por solicitud con el texto completo. NO usar para obras. NO usar dos veces."""
    r = servicio.procesar_solicitud(texto, canal, TENANT)
    return {"ok": True, "resultado": r["resultado"], "numero": r.get("numero"), "motivo": r.get("motivo"),
            "totales": r.get("totales")}


@tool
def consultar_cotizacion(numero: str) -> dict:
    """Devuelve estado y totales de una cotización DT-26-###. SOLO LEE. NO inventar si ok=false."""
    c = registro.obtener(TENANT, numero)
    if c is None:
        return {"ok": False, "error": f"No existe {numero}", "que_hacer": "Verificar el número con el cliente."}
    return {"ok": True, "estado": c["estado"], "totales": c.get("totales"), "empresa": c["empresa"]}


@tool
def registrar_aceptacion(texto: str) -> dict:
    """Registra la aceptación del cliente y propone fecha de visita. NO agenda: la confirma una persona."""
    r = servicio.procesar_aceptacion(texto, TENANT)
    return {"ok": r["resultado"] == "pendiente_confirmacion", "resultado": r["resultado"],
            "numero": r.get("numero"), "fecha_propuesta": r.get("fecha"), "mensaje": r.get("mensaje")}


def delimitar(texto: str) -> str:
    return PLANTILLA_SOLICITUD.format(texto=texto)
