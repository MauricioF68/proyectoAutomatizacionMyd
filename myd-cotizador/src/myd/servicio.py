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

from . import config, entrega, registro, respuestas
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

def procesar_solicitud(texto: str, canal: str = "correo", tenant_id: str | None = None,
                       remitente: str | None = None, correo_ref: dict | None = None) -> dict:
    """Recibe una solicitud y corre el grafo hasta un final o hasta la pausa de aprobación humana."""
    t = _tenant(tenant_id)
    cot, _ = _grafos()
    thread_id = f"{t}:cot:{uuid.uuid4().hex[:12]}"
    cfg = config_ejecucion(thread_id, t, "cotizar", config.RECURSION_LIMIT)
    entrada = {"texto": texto, "canal": canal, "tenant_id": t, "thread_id": thread_id}
    if remitente:
        entrada.update(remitente=remitente, correo_ref=correo_ref or {})
    cot.invoke(entrada, cfg)
    estado = cot.get_state(cfg)
    return _resumen(estado.values, thread_id, bool(estado.next))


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

def procesar_aceptacion(texto: str, tenant_id: str | None = None, remitente: str | None = None,
                        correo_ref: dict | None = None) -> dict:
    t = _tenant(tenant_id)
    _, ag = _grafos()
    thread_id = f"{t}:agenda:{uuid.uuid4().hex[:12]}"
    cfg = config_ejecucion(thread_id, t, "agendar", config.RECURSION_LIMIT)
    entrada = {"texto": texto, "tenant_id": t, "thread_id": thread_id}
    if remitente:
        entrada.update(remitente=remitente, correo_ref=correo_ref or {})
    ag.invoke(entrada, cfg)
    estado = ag.get_state(cfg)
    return _resumen(estado.values, thread_id, bool(estado.next))


def confirmar_agenda(numero: str, aprobado: bool, aprobador: str, tenant_id: str | None = None,
                     fecha: date | str | None = None, tecnico: dict | None = None) -> dict:
    t = _tenant(tenant_id)
    cotz = registro.obtener(t, numero)
    if cotz is None or not cotz.get("agenda_thread"):
        raise ValueError(f"{numero} no tiene una aceptación pendiente de agenda")
    _, ag = _grafos()
    cfg = config_ejecucion(cotz["agenda_thread"], t, "confirmar_agenda", config.RECURSION_LIMIT)
    if ag.get_state(cfg).next != ("agendar",):
        raise ValueError(f"{numero} no está pendiente de confirmación (estado: {cotz['estado']})")
    ag.update_state(cfg, {"confirmacion": {"aprobado": aprobado, "aprobador": aprobador,
                                           "fecha": str(fecha) if fecha else None, "tecnico": tecnico}})
    ag.invoke(None, cfg)
    estado = ag.get_state(cfg)
    return _resumen(estado.values, cotz["agenda_thread"], bool(estado.next))


def estado_hilo(thread_id: str, flujo: str = "cotizacion") -> dict:
    cot, ag = _grafos()
    g = cot if flujo == "cotizacion" else ag
    e = g.get_state({"configurable": {"thread_id": thread_id}})
    return {"valores": e.values, "siguiente": e.next}


# ---- Respuestas al cliente y reintentos -----------------------------------------------------

def respuestas_pendientes(tenant_id: str | None = None) -> list[dict]:
    return respuestas.listar(_tenant(tenant_id))


def resolver_respuesta(respuesta_id: str, aprobado: bool, actor: str, tenant_id: str | None = None,
                       cuerpo: str | None = None) -> dict:
    return respuestas.resolver(_tenant(tenant_id), respuesta_id, aprobado, actor, cuerpo)


def reintentar_envio(numero: str, actor: str, tenant_id: str | None = None) -> dict:
    """Reintenta el correo de una cotización ya aprobada cuyo envío falló (no vuelve a pedir aprobación)."""
    t = _tenant(tenant_id)
    if not any(e["evento"] == "decision_humana" and e["detalle"].get("aprobado") for e in registro.eventos(t, numero)):
        raise ValueError(f"{numero} no tiene una aprobación humana registrada")
    return entrega.enviar_cotizacion(t, numero, actor)


# ---- Bandeja de solicitudes (vista por caso) --------------------------------------------------

def bandeja_casos(tenant_id: str | None = None, pestana: str = "solicitudes", todos: bool = False) -> dict:
    from . import casos
    return casos.listar(_tenant(tenant_id), pestana, todos)


def caso(mensaje_id: str, tenant_id: str | None = None) -> dict:
    from . import casos
    return casos.obtener(mensaje_id, _tenant(tenant_id))


def completar_datos(mensaje_id: str, datos: dict, actor: str, tenant_id: str | None = None) -> dict:
    """Una persona corrige o completa lo que entendió el sistema y se vuelve a cotizar por el flujo normal.

    El precio lo sigue calculando el motor (invariante 2) y la nueva cotización espera aprobación (invariante 3).
    Lo que se deja atrás (borrador anterior, pedido de datos sin enviar) se descarta sin escribir al cliente.
    """
    from . import bandeja, casos
    t = _tenant(tenant_id)
    c = casos.obtener(mensaje_id, t)
    cot = c.get("cotizacion")
    if cot and cot["estado"] not in ("borrador",):
        raise ValueError(f"La cotización {cot['numero']} ya está {cot['estado']}; no se puede reemplazar")
    if not (datos.get("items") and datos.get("ruc")):
        raise ValueError("Indica al menos el RUC y un equipo")
    if c.get("respuesta"):
        respuestas.resolver(t, c["respuesta"]["id"], False, actor)
    if cot:
        revisar_cotizacion(cot["numero"], {"aprobado": False, "aprobador": actor,
                                           "feedback": "Reemplazada: datos corregidos en la bandeja"}, t)
        for r in respuestas.listar(t):
            if r.get("numero") == cot["numero"] and r["motivo"] == "rechazo":
                respuestas.resolver(t, r["id"], False, actor)      # aviso interno: no se escribe al cliente
    texto = casos.texto_desde_datos(datos)
    ref = (cot or {}).get("correo_ref") or {"hilo": mensaje_id, "message_id": ""}
    if not cot:
        from .bandeja import _cx
        with _cx() as cx:
            f = cx.execute("SELECT hilo, message_id FROM mensajes_correo WHERE tenant_id=? AND id=?", (t, mensaje_id)).fetchone()
        ref = {"hilo": f["hilo"], "message_id": f["message_id"]}
    r = procesar_solicitud(texto, "correo", t, remitente=c.get("remitente"), correo_ref=ref)
    res = {"resultado": r.get("resultado"), "numero": r.get("numero"), "mensaje": r.get("mensaje"), "thread_id": r.get("thread_id")}
    bandeja.actualizar(mensaje_id, t, actor, "procesado", res, tipo="solicitud")
    registro.registrar_evento(t, r.get("numero"), "datos_corregidos", actor=actor, mensaje=mensaje_id,
                              anterior=(cot or {}).get("numero"), datos=datos)
    return res


def marcar_atendido(mensaje_id: str, nota: str, actor: str, tenant_id: str | None = None) -> dict:
    """Cierra un caso que se resolvió fuera del sistema (p. ej. una obra escalada atendida por ingeniería)."""
    from . import bandeja
    t = _tenant(tenant_id)
    if not nota.strip():
        raise ValueError("Indica cómo se atendió")
    bandeja.actualizar(mensaje_id, t, actor, "atendido")
    registro.registrar_evento(t, None, "caso_atendido", actor=actor, mensaje=mensaje_id, nota=nota)
    return {"id": mensaje_id, "estado": "atendido"}
