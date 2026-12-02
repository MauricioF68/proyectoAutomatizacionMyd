"""Bandeja de solicitudes: une cada correo con su cotización, su respuesta pendiente y su historial.

Un "caso" es un correo recibido visto desde el negocio: qué estado tiene y qué acción le toca a una persona.
Este módulo solo LEE y arma la vista; las acciones (aprobar, rechazar, ajustar precios, responder) siguen
pasando por servicio.py y el grafo, con aprobación humana (invariantes 3 y 14). No calcula precios (invariante 2).
"""
from __future__ import annotations

import json
import re
from typing import Any

from . import bandeja, config, registro, respuestas

PESTANAS = ("solicitudes", "por_revisar", "aceptaciones", "archivados")

# estado de negocio -> (texto, tono, ¿requiere acción de una persona?)
ESTADOS: dict[str, tuple[str, str, bool]] = {
    "por_aprobar": ("Por aprobar", "amber", True),
    "falta_informacion": ("Falta información", "amber", True),
    "pedido_datos_enviado": ("Esperando datos del cliente", "blue", False),
    "escalada": ("Escalada", "red", True),
    "duplicada": ("Duplicada", "violet", True),
    "enviada": ("Enviada", "blue", False),
    "no_entregada": ("No entregada", "red", True),
    "rechazada": ("Rechazada", "slate", False),
    "aviso_rechazo": ("Rechazada · aviso por enviar", "amber", True),
    "aceptada": ("Aceptada · por agendar", "violet", True),
    "ganada": ("Aceptada por el cliente", "violet", False),   # en la solicitud; la acción vive en la aceptación
    "agendada": ("Agendada", "green", False),
    "vencida": ("Vencida", "slate", False),
    "atendida": ("Atendida", "green", False),
    "dudoso": ("Por revisar", "amber", True),
    "error": ("Error al procesar", "red", True),
    "archivado": ("Archivado", "slate", False),
    "rebote": ("Rebote · no entregado", "red", False),
    "en_proceso": ("En proceso", "slate", False),
}

_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def es_rebote(m: dict) -> bool:
    rem = (m.get("remitente") or "").lower()
    return rem.startswith(("mailer-daemon@", "postmaster@")) or "delivery status notification" in (m.get("asunto") or "").lower()


def destinatarios_rebotados(m: dict) -> list[str]:
    """Direcciones a las que no se pudo entregar (se leen del cuerpo del rebote)."""
    propios = {(m.get("remitente") or "").lower()}
    vistos: list[str] = []
    for d in _CORREO.findall(m.get("cuerpo") or ""):
        d = d.lower().rstrip(".")
        if d not in propios and not d.startswith(("mailer-daemon@", "postmaster@")) and "googlemail.com" not in d and d not in vistos:
            vistos.append(d)
    return vistos[:5]


_QUE_ENVIO = {"estado_agendada": "invitación de agenda al técnico", "estado_enviada": "envío de la cotización",
              "respuesta_enviada": "respuesta al cliente"}


def causa_rebote(t: str, direccion: str, hasta: str) -> dict | None:
    """Busca el envío que causó el rebote: el último evento antes del rebote que menciona esa dirección."""
    with registro.conexion() as cx:
        f = cx.execute("SELECT numero, evento, fecha FROM eventos WHERE tenant_id=? AND detalle LIKE ? AND fecha<=? "
                       "ORDER BY id DESC LIMIT 1", (t, f'%"{direccion}"%', hasta)).fetchone()
    if f is None:
        return None
    return {"numero": f["numero"], "evento": f["evento"], "que": _QUE_ENVIO.get(f["evento"], f["evento"].replace("_", " ")),
            "fecha": f["fecha"]}


def _ref_coincide(ref: dict, m: dict) -> bool:
    return bool(ref) and ((ref.get("hilo") and ref.get("hilo") == m.get("hilo")) or
                          (ref.get("message_id") and ref.get("message_id") == m.get("message_id")))


def _resumen_pedido(cot: dict | None, ext: dict | None, asunto: str) -> str:
    """Texto corto de lo que pidió el cliente, a partir de lo que entendió el sistema."""
    items: list[str] = []
    if ext and ext.get("items"):
        for i in ext["items"]:
            items.append(f"{i.get('cantidad', 1)} {i.get('equipo')}{' ' + i['potencia'] if i.get('potencia') else ''} · {i.get('servicio')}")
    elif cot and cot.get("clave") and "|" in cot["clave"]:
        for parte in cot["clave"].split("|", 1)[1].split(","):
            m = re.match(r"(.+?)-(.+?)-(.+?)-x(\d+)$", parte)
            if m:
                eq, pot, sv, n = m.groups()
                items.append(f"{n} {eq}{'' if pot == 'None' else ' ' + pot} · {sv}")
    ciudad = (ext or {}).get("ciudad") or (cot or {}).get("ciudad")
    urgente = (ext or {}).get("urgente") or (cot or {}).get("urgente")
    extras = [x for x in (ciudad.capitalize() if ciudad else None, "URGENTE" if urgente else None) if x]
    return "; ".join(items + extras) if items else asunto


def _ext(thread_id: str | None) -> dict | None:
    if not thread_id:
        return None
    try:
        from . import servicio
        return (servicio.estado_hilo(thread_id).get("valores") or {}).get("ext")
    except Exception:  # noqa: BLE001 - un hilo sin checkpoint no impide mostrar el caso
        return None


def _estado(m: dict, cot: dict | None, resp: dict | None, rebotados: set[str]) -> str:
    res = m.get("resultado") or {}
    if m.get("estado") == "atendido":
        return "atendida"
    if es_rebote(m):
        return "rebote"
    if m.get("estado") == "error":
        return "error"
    if m.get("tipo") == "dudoso" and m.get("estado") == "pendiente_revision":
        return "dudoso"
    if m.get("tipo") == "no_relacionado" or m.get("estado") == "archivado":
        return "archivado"
    if resp and resp["motivo"] == "rechazo":
        return "aviso_rechazo"
    if resp and resp["motivo"] == "duplicado":
        return "duplicada"
    if cot:
        e = cot["estado"]
        if e == "enviada" and (m.get("remitente") or "").lower() in rebotados:
            return "no_entregada"
        if m.get("tipo") == "aceptacion":
            return {"aceptada": "aceptada", "agendada": "agendada"}.get(e, e if e in ESTADOS else "en_proceso")
        if e == "aceptada":
            return "ganada"
        return {"borrador": "por_aprobar"}.get(e, e if e in ESTADOS else "en_proceso")
    r = res.get("resultado")
    if r == "datos_incompletos":
        return "falta_informacion" if resp else "pedido_datos_enviado"
    if r == "escalada":
        return "escalada"
    if r == "duplicado":
        return "duplicada" if resp else "en_proceso"
    return "en_proceso"


def _pestana(m: dict, estado: str) -> str:
    if estado in ("dudoso", "error"):
        return "por_revisar"
    if estado in ("archivado", "rebote"):
        return "archivados"
    if m.get("tipo") == "aceptacion":
        return "aceptaciones"
    return "solicitudes"


def _armar(t: str, mensajes: list[dict], cots: dict[str, dict], resps: list[dict], rebotados: set[str],
           detalle: bool = False) -> list[dict]:
    casos = []
    for m in mensajes:
        numero = m.get("numero") or (m.get("resultado") or {}).get("numero")
        cot = cots.get(numero) if numero else None
        resp = next((r for r in resps if _ref_coincide(r.get("ref") or {}, m)), None)
        if resp is None and numero:
            resp = next((r for r in resps if r.get("numero") == numero and r["motivo"] in ("rechazo", "duplicado")), None)
        estado = _estado(m, cot, resp, rebotados)
        texto, tono, accion = ESTADOS[estado]
        thread = (cot or {}).get("thread_id") or (m.get("resultado") or {}).get("thread_id")
        ext = _ext(thread) if (detalle or not cot) else None
        caso = {
            "id": m["id"], "recibido": m["recibido"], "remitente": m.get("remitente"), "asunto": m.get("asunto"),
            "tipo": m.get("tipo"), "confianza": m.get("confianza"), "motivo_clasificacion": m.get("motivo"),
            "estado": estado, "estado_texto": texto, "tono": tono, "requiere_accion": accion,
            "pestana": _pestana(m, estado), "numero": numero if cot else None,
            "empresa": (cot or {}).get("empresa") or (ext or {}).get("empresa"),
            "ruc": (cot or {}).get("ruc") or (ext or {}).get("ruc"),
            "pedido": _resumen_pedido(cot, ext, m.get("asunto") or ""),
            "total": ((cot or {}).get("totales") or {}).get("total"),
            "respuesta_id": resp["id"] if resp else None,
        }
        if estado == "rebote":
            caso["no_entregado_a"] = destinatarios_rebotados(m)
            causas = [x for d in caso["no_entregado_a"] if (x := causa_rebote(t, d, m["recibido"]))]
            if causas:
                caso["causa"] = causas[0]
                caso["numero"] = causas[0]["numero"]
                caso["pedido"] = f"{causas[0]['que'].capitalize()} de {causas[0]['numero']}"
        if detalle:
            caso.update(cuerpo=m.get("cuerpo"), resultado=m.get("resultado"), entendido=ext, cotizacion=cot, respuesta=resp)
        casos.append(caso)
    return casos


def _datos(t: str) -> tuple[list[dict], dict[str, dict], list[dict], set[str]]:
    mensajes = bandeja.listar(t, limite=500)
    cots = {c["numero"]: c for c in registro.listar(t)}
    resps = respuestas.listar(t, "pendiente")
    rebotados = {d for m in mensajes if es_rebote(m) for d in destinatarios_rebotados(m)}
    return mensajes, cots, resps, rebotados


def listar(tenant_id: str | None = None, pestana: str = "solicitudes", todos: bool = False) -> dict[str, Any]:
    """Casos de una pestaña (por defecto solo los que requieren acción) y contadores de pendientes por pestaña."""
    t = tenant_id or config.TENANT_POR_DEFECTO
    if pestana not in PESTANAS:
        raise ValueError(f"Pestaña no válida: {pestana}")
    mensajes, cots, resps, rebotados = _datos(t)
    casos = _armar(t, mensajes, cots, resps, rebotados)
    contadores = {p: sum(1 for c in casos if c["pestana"] == p and c["requiere_accion"]) for p in PESTANAS}
    contadores["archivados"] = sum(1 for c in casos if c["pestana"] == "archivados")
    sel = [c for c in casos if c["pestana"] == pestana and (todos or c["requiere_accion"] or pestana == "archivados")]
    return {"casos": sel, "contadores": contadores}


def obtener(mensaje_id: str, tenant_id: str | None = None) -> dict:
    """Detalle completo de un caso: correo, lo que entendió el sistema, cotización, respuesta y trazabilidad."""
    t = tenant_id or config.TENANT_POR_DEFECTO
    mensajes, cots, resps, rebotados = _datos(t)
    m = next((x for x in mensajes if x["id"] == mensaje_id), None)
    if m is None:
        raise ValueError(f"No existe el correo {mensaje_id}")
    caso = _armar(t, [m], cots, resps, rebotados, detalle=True)[0]
    caso["eventos"] = eventos_caso(t, m["id"], caso["numero"], caso["respuesta_id"])
    if caso["numero"] and (m.get("remitente") or "").lower() in rebotados:
        caso["no_entregado"] = True
    if caso["numero"] and caso["estado"] != "rebote":     # rebotes de envíos de este caso (p. ej. invitación al técnico)
        caso["rebotes"] = [{"direccion": d, "que": x["que"], "fecha": r["recibido"]}
                           for r in mensajes if es_rebote(r) for d in destinatarios_rebotados(r)
                           if (x := causa_rebote(t, d, r["recibido"])) and x["numero"] == caso["numero"]]
    return caso


def eventos_caso(t: str, mensaje_id: str, numero: str | None, respuesta_id: str | None) -> list[dict]:
    with registro.conexion() as cx:
        q = "SELECT * FROM eventos WHERE tenant_id=? AND (detalle LIKE ?"
        a: list[Any] = [t, f'%"mensaje": "{mensaje_id}"%']
        if numero:
            q += " OR numero=?"
            a.append(numero)
        if respuesta_id:
            q += " OR detalle LIKE ?"
            a.append(f'%"{respuesta_id}"%')
        filas = cx.execute(q + ") ORDER BY id", a).fetchall()
    return [dict(f) | {"detalle": json.loads(f["detalle"] or "{}")} for f in filas]


SERVICIO_TEXTO = {"preventivo": "mantenimiento preventivo", "correctivo": "mantenimiento correctivo",
                  "diagnostico": "diagnóstico técnico", "instalacion": "instalación y puesta en marcha",
                  "termografia": "inspección termográfica"}
EQUIPO_TEXTO = {"variador": "variador(es) de frecuencia", "tablero": "tablero(s) eléctrico(s)", "motor": "motor(es) eléctrico(s)",
                "arrancador": "arrancador(es) suave(s)", "plc": "PLC", "banco_condensadores": "banco(s) de condensadores"}


def texto_desde_datos(d: dict) -> str:
    """Arma una solicitud limpia con los datos corregidos por una persona (se cotiza por el flujo normal)."""
    partes = [f"Empresa: {d.get('empresa') or ''}", f"RUC: {d.get('ruc') or ''}"]
    for i in d.get("items") or []:
        pot = f" de {i['potencia']}" if i.get("potencia") else ""
        sv = SERVICIO_TEXTO.get(i.get("servicio") or "preventivo", i.get("servicio"))
        eq = EQUIPO_TEXTO.get(i.get("equipo") or "", i.get("equipo"))
        partes.append(f"Solicita {sv} de {i.get('cantidad', 1)} {eq}{pot}.")
    if d.get("ciudad"):
        partes.append(f"Ubicación: {d['ciudad']}.")
    if d.get("urgente"):
        partes.append("Atención urgente.")
    return "\n".join(partes)
