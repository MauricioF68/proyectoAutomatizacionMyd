"""Fachada del sistema: la usan el panel, el servidor MCP, los agentes, la suite y el despliegue.

Ningún cliente toca el grafo directamente: todo pasa por estas funciones, que fijan el tenant,
el thread_id, los límites y la trazabilidad.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import date
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver

from . import config, registro
from .contratos import Aprobacion
from .graph import construir_agenda, construir_cotizacion
from .observabilidad import config_ejecucion

_apps: dict[str, tuple[Any, Any]] = {}


def _grafos() -> tuple[Any, Any]:
    """Compila los grafos con un checkpointer SQLite persistente (sobrevive a reinicios y redespliegues)."""
    ruta = str(config.checkpoints_path())
    if ruta not in _apps:
        cx = sqlite3.connect(ruta, check_same_thread=False)
        saver = SqliteSaver(cx)
        _apps[ruta] = (construir_cotizacion(saver), construir_agenda(saver))
    return _apps[ruta]


def _tenant(tenant_id: str | None) -> str:
    return tenant_id or config.TENANT_POR_DEFECTO


def _resumen(valores: dict, thread_id: str, pendiente: bool) -> dict:
    r = {k: v for k, v in valores.items() if k not in ("paquetes",)}
    r.update(thread_id=thread_id, pendiente=pendiente)
    return r


# ---- P01 + P02 -----------------------------------------------------------------------------

def procesar_solicitud(texto: str, canal: str = "correo", tenant_id: str | None = None) -> dict:
    """Recibe una solicitud y corre el grafo hasta un final o hasta la pausa de aprobación humana."""
    t = _tenant(tenant_id)
    cot, _ = _grafos()
    thread_id = f"{t}:cot:{uuid.uuid4().hex[:12]}"
    cfg = config_ejecucion(thread_id, t, "cotizar", config.RECURSION_LIMIT)
    cot.invoke({"texto": texto, "canal": canal, "tenant_id": t, "thread_id": thread_id}, cfg)
    estado = cot.get_state(cfg)
    v = estado.values
    # Toda solicitud deja huella, aunque no genere número (escalada, incompleta, duplicada): base de la reportería.
    registro.registrar_evento(t, v.get("numero"), "solicitud_recibida", canal=canal, resultado=v.get("resultado"),
                              decision=v.get("decision"), empresa=(v.get("ext") or {}).get("empresa"))
    return _resumen(v, thread_id, bool(estado.next))


def revisar_cotizacion(numero: str, aprobacion: dict | Aprobacion, tenant_id: str | None = None) -> dict:
    """Compuerta HITL: registra la decisión humana y reanuda el grafo desde el checkpoint."""
    t = _tenant(tenant_id)
    a = aprobacion if isinstance(aprobacion, Aprobacion) else Aprobacion.model_validate(aprobacion)
    cotz = registro.obtener(t, numero)
    if cotz is None:
        raise ValueError(f"No existe la cotización {numero} en este tenant")
    cot, _ = _grafos()
    cfg = config_ejecucion(cotz["thread_id"], t, "revisar", config.RECURSION_LIMIT)
    estado = cot.get_state(cfg)
    if estado.next != ("revision_humana",):
        raise ValueError(f"La cotización {numero} no está pendiente de aprobación (estado: {cotz['estado']})")
    registro.registrar_evento(t, numero, "decision_humana", actor=a.aprobador, aprobado=a.aprobado,
                              feedback=a.feedback, precios={k: str(v) for k, v in a.precios.items()})
    cot.update_state(cfg, {"aprobacion": a.model_dump(mode="json")})
    cot.invoke(None, cfg)
    estado = cot.get_state(cfg)
    return _resumen(estado.values, cotz["thread_id"], bool(estado.next))


def pendientes(tenant_id: str | None = None) -> list[dict]:
    return registro.listar(_tenant(tenant_id), "borrador")


# ---- P03 -----------------------------------------------------------------------------------

def procesar_aceptacion(texto: str, tenant_id: str | None = None) -> dict:
    t = _tenant(tenant_id)
    _, ag = _grafos()
    thread_id = f"{t}:agenda:{uuid.uuid4().hex[:12]}"
    cfg = config_ejecucion(thread_id, t, "agendar", config.RECURSION_LIMIT)
    ag.invoke({"texto": texto, "tenant_id": t, "thread_id": thread_id}, cfg)
    estado = ag.get_state(cfg)
    return _resumen(estado.values, thread_id, bool(estado.next))


def confirmar_agenda(numero: str, aprobado: bool, aprobador: str, tenant_id: str | None = None,
                     fecha: date | str | None = None) -> dict:
    t = _tenant(tenant_id)
    cotz = registro.obtener(t, numero)
    if cotz is None or not cotz.get("agenda_thread"):
        raise ValueError(f"{numero} no tiene una aceptación pendiente de agenda")
    _, ag = _grafos()
    cfg = config_ejecucion(cotz["agenda_thread"], t, "confirmar_agenda", config.RECURSION_LIMIT)
    if ag.get_state(cfg).next != ("agendar",):
        raise ValueError(f"{numero} no está pendiente de confirmación (estado: {cotz['estado']})")
    ag.update_state(cfg, {"confirmacion": {"aprobado": aprobado, "aprobador": aprobador,
                                           "fecha": str(fecha) if fecha else None}})
    ag.invoke(None, cfg)
    estado = ag.get_state(cfg)
    return _resumen(estado.values, cotz["agenda_thread"], bool(estado.next))


def estado_hilo(thread_id: str, flujo: str = "cotizacion") -> dict:
    cot, ag = _grafos()
    g = cot if flujo == "cotizacion" else ag
    e = g.get_state({"configurable": {"thread_id": thread_id}})
    return {"valores": e.values, "siguiente": e.next}
