"""P00 · Bandeja de correo: lee cada correo una sola vez, lo clasifica y lo deriva.

  solicitud       -> P01/P02 (cotización con aprobación humana)
  aceptacion      -> P03 (agenda con confirmación humana)
  dudoso          -> queda para revisión humana (la persona lo reclasifica)
  no_relacionado  -> se etiqueta "MYD/No relacionado" y se registra; no se borra ni va a Spam

Idempotencia: tabla mensajes_correo (clave tenant + id del mensaje). Si llega el aviso y también lo
encuentra la revisión de respaldo, el segundo intento no hace nada.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from . import config, registro, servicio
from .clasificador import get_clasificador
from .integraciones import MensajeEntrante, get_correo

ESQUEMA = """
CREATE TABLE IF NOT EXISTS mensajes_correo (tenant_id TEXT NOT NULL, id TEXT NOT NULL, message_id TEXT, hilo TEXT,
  remitente TEXT, nombre TEXT, asunto TEXT, cuerpo TEXT, recibido TEXT NOT NULL, tipo TEXT, confianza REAL, motivo TEXT,
  numero TEXT, estado TEXT NOT NULL, resultado TEXT, actor TEXT, PRIMARY KEY (tenant_id, id));
"""
ETIQUETA = {"solicitud": "MYD/procesado", "aceptacion": "MYD/procesado", "dudoso": "MYD/dudoso",
            "no_relacionado": "MYD/No relacionado"}


@contextmanager
def _cx():
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        yield cx


def _ref(m: MensajeEntrante) -> dict:
    return {"hilo": m.hilo, "message_id": m.message_id}


def _derivar(t: str, tipo: str, m: MensajeEntrante) -> dict[str, Any]:
    texto = f"Asunto: {m.asunto}\n{m.cuerpo}"
    if tipo == "solicitud":
        r = servicio.procesar_solicitud(texto, "correo", t, remitente=m.remitente, correo_ref=_ref(m))
    elif tipo == "aceptacion":
        r = servicio.procesar_aceptacion(texto, t, remitente=m.remitente, correo_ref=_ref(m))
    else:
        return {"resultado": tipo}
    return {"resultado": r.get("resultado"), "numero": r.get("numero"), "mensaje": r.get("mensaje"),
            "thread_id": r.get("thread_id")}   # permite mostrar después lo que entendió el sistema


def procesar_mensaje(m: MensajeEntrante, tenant_id: str | None = None) -> dict:
    t = tenant_id or config.TENANT_POR_DEFECTO
    with _cx() as cx:
        if cx.execute("SELECT 1 FROM mensajes_correo WHERE tenant_id=? AND id=?", (t, m.id)).fetchone():
            return {"id": m.id, "omitido": True}
        cx.execute("INSERT INTO mensajes_correo (tenant_id, id, message_id, hilo, remitente, nombre, asunto, cuerpo, recibido, estado) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?)", (t, m.id, m.message_id, m.hilo, m.remitente, m.nombre, m.asunto,
                                                    m.cuerpo[:20000], datetime.now().isoformat(timespec="seconds"), "recibido"))
    c = get_clasificador().clasificar(m.remitente, m.asunto, m.cuerpo)
    registro.registrar_evento(t, c.get("numero_cotizacion"), "correo_clasificado", tipo=c["tipo"], confianza=c["confianza"],
                              motivo=c["motivo"], mensaje=m.id, remitente=m.remitente)
    try:
        res = _derivar(t, c["tipo"], m)
        estado = {"dudoso": "pendiente_revision", "no_relacionado": "archivado"}.get(c["tipo"], "procesado")
    except Exception as e:  # noqa: BLE001 - el correo queda marcado con error y visible; no se pierde
        res, estado = {"resultado": "error", "error": f"{type(e).__name__}: {e}"}, "error"
    with _cx() as cx:
        cx.execute("UPDATE mensajes_correo SET tipo=?, confianza=?, motivo=?, numero=?, estado=?, resultado=? WHERE tenant_id=? AND id=?",
                   (c["tipo"], c["confianza"], c["motivo"], res.get("numero") or c.get("numero_cotizacion"), estado,
                    json.dumps(res, ensure_ascii=False, default=str), t, m.id))
    if estado != "error":
        get_correo().marcar_procesado(m, ETIQUETA[c["tipo"]], leido=c["tipo"] in ("solicitud", "aceptacion"))
    return {"id": m.id, "tipo": c["tipo"], "estado": estado, **res}


def procesar_nuevos(tenant_id: str | None = None, maximo: int = 10) -> list[dict]:
    """Lee los correos nuevos (por aviso de Gmail o por la revisión de respaldo) y procesa cada uno."""
    return [procesar_mensaje(m, tenant_id) for m in get_correo().leer_nuevos(maximo)]


def listar(tenant_id: str | None = None, estado: str | None = None, limite: int = 200) -> list[dict]:
    t = tenant_id or config.TENANT_POR_DEFECTO
    q, a = "SELECT * FROM mensajes_correo WHERE tenant_id=?", [t]
    if estado:
        q += " AND estado=?"
        a.append(estado)
    with _cx() as cx:
        filas = cx.execute(q + " ORDER BY recibido DESC LIMIT ?", [*a, limite]).fetchall()
    return [dict(f, resultado=json.loads(f["resultado"] or "{}")) for f in filas]


def actualizar(mensaje_id: str, tenant_id: str, actor: str, estado: str, resultado: dict | None = None,
               tipo: str | None = None) -> None:
    """Registra en el correo el resultado de una acción humana sobre el caso (completar datos, marcar atendido)."""
    with _cx() as cx:
        f = cx.execute("SELECT resultado, tipo FROM mensajes_correo WHERE tenant_id=? AND id=?", (tenant_id, mensaje_id)).fetchone()
        if f is None:
            raise ValueError(f"No existe el mensaje {mensaje_id}")
        res = resultado if resultado is not None else json.loads(f["resultado"] or "{}")
        cx.execute("UPDATE mensajes_correo SET estado=?, resultado=?, numero=?, tipo=?, actor=? WHERE tenant_id=? AND id=?",
                   (estado, json.dumps(res, ensure_ascii=False, default=str), res.get("numero"), tipo or f["tipo"], actor,
                    tenant_id, mensaje_id))


def reclasificar(mensaje_id: str, tipo: str, actor: str, tenant_id: str | None = None) -> dict:
    """Una persona decide qué es un correo dudoso (o corrige uno mal clasificado) y el sistema lo deriva."""
    if tipo not in ETIQUETA:
        raise ValueError(f"Tipo no válido: {tipo}")
    t = tenant_id or config.TENANT_POR_DEFECTO
    with _cx() as cx:
        f = cx.execute("SELECT * FROM mensajes_correo WHERE tenant_id=? AND id=?", (t, mensaje_id)).fetchone()
    if f is None:
        raise ValueError(f"No existe el mensaje {mensaje_id}")
    if f["estado"] == "procesado":
        raise ValueError("Ese correo ya generó una cotización o una agenda; no se vuelve a derivar")
    m = MensajeEntrante(id=f["id"], remitente=f["remitente"], nombre=f["nombre"] or "", asunto=f["asunto"] or "",
                        cuerpo=f["cuerpo"] or "", hilo=f["hilo"] or "", message_id=f["message_id"] or "")
    res = _derivar(t, tipo, m)
    estado = {"dudoso": "pendiente_revision", "no_relacionado": "archivado"}.get(tipo, "procesado")
    with _cx() as cx:
        cx.execute("UPDATE mensajes_correo SET tipo=?, estado=?, resultado=?, actor=?, numero=? WHERE tenant_id=? AND id=?",
                   (tipo, estado, json.dumps(res, ensure_ascii=False, default=str), actor, res.get("numero"), t, mensaje_id))
    registro.registrar_evento(t, res.get("numero"), "correo_reclasificado", actor=actor, mensaje=mensaje_id,
                              anterior=f["tipo"], nuevo=tipo)
    get_correo().marcar_procesado(m, ETIQUETA[tipo], leido=tipo in ("solicitud", "aceptacion"))
    return {"id": mensaje_id, "tipo": tipo, "estado": estado, **res}


