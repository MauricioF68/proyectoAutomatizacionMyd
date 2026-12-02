"""Respuestas al cliente que esperan aprobación humana (pedir datos, duplicado, rechazo, recordatorio).

Nada sale al cliente sin que una persona lo apruebe (constitución, iteración 3). Las cotizaciones
aprobadas en la bandeja sí salen al instante, porque esa aprobación ya es la decisión humana.
"""
from __future__ import annotations

import json
import secrets
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import registro
from .integraciones import get_correo

ESQUEMA = """
CREATE TABLE IF NOT EXISTS respuestas (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, numero TEXT, motivo TEXT NOT NULL,
  destino TEXT NOT NULL, asunto TEXT NOT NULL, cuerpo TEXT NOT NULL, adjunto TEXT, ref TEXT, estado TEXT NOT NULL,
  creado TEXT NOT NULL, actor TEXT, enviado TEXT, id_envio TEXT);
"""

FIRMA = "\n\nAtentamente,\nÁrea comercial\nMYD Controles Industriales S.R.L.\nGuadalupe, La Libertad"


@contextmanager
def _cx():
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        yield cx


def proponer(tenant_id: str, motivo: str, destino: str, asunto: str, cuerpo: str, numero: str | None = None,
             ref: dict | None = None, adjunto: str | None = None) -> str:
    rid = "R" + secrets.token_hex(5)
    with _cx() as cx:
        cx.execute("INSERT INTO respuestas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (rid, tenant_id, numero, motivo, destino, asunto, cuerpo + FIRMA, adjunto, json.dumps(ref or {}),
                    "pendiente", datetime.now().isoformat(timespec="seconds"), None, None, None))
    registro.registrar_evento(tenant_id, numero, "respuesta_propuesta", motivo=motivo, destino=destino, respuesta=rid)
    return rid


def listar(tenant_id: str, estado: str | None = "pendiente") -> list[dict]:
    with _cx() as cx:
        q, a = "SELECT * FROM respuestas WHERE tenant_id=?", [tenant_id]
        if estado:
            q += " AND estado=?"
            a.append(estado)
        return [dict(f, ref=json.loads(f["ref"] or "{}")) for f in cx.execute(q + " ORDER BY creado DESC", a).fetchall()]


def resolver(tenant_id: str, rid: str, aprobado: bool, actor: str, cuerpo: str | None = None) -> dict:
    """La persona aprueba (se envía, opcionalmente con el texto editado) o descarta la respuesta."""
    with _cx() as cx:
        f = cx.execute("SELECT * FROM respuestas WHERE tenant_id=? AND id=?", (tenant_id, rid)).fetchone()
        if f is None or f["estado"] != "pendiente":
            raise ValueError(f"La respuesta {rid} no existe o ya fue resuelta")
        f = dict(f)
    estado, id_envio = "descartada", None
    if aprobado:
        id_envio = get_correo().enviar(f["destino"], f["asunto"], cuerpo or f["cuerpo"],
                                       Path(f["adjunto"]) if f["adjunto"] else None, json.loads(f["ref"] or "{}"))
        estado = "enviada"
    with _cx() as cx:
        cx.execute("UPDATE respuestas SET estado=?, actor=?, enviado=?, id_envio=?, cuerpo=? WHERE tenant_id=? AND id=?",
                   (estado, actor, datetime.now().isoformat(timespec="seconds"), id_envio, cuerpo or f["cuerpo"], tenant_id, rid))
    registro.registrar_evento(tenant_id, f["numero"], f"respuesta_{estado}", actor=actor, respuesta=rid, destino=f["destino"])
    return {"id": rid, "estado": estado, "id_envio": id_envio}


# ------------------------------- plantillas ------------------------------------------------

def texto_pedir_datos(faltan: str) -> str:
    return (f"Estimado cliente:\n\nGracias por escribirnos. Para preparar su cotización necesitamos {faltan}.\n"
            "Puede responder este mismo correo con esos datos.")


def texto_duplicado(numero: str) -> str:
    return (f"Estimado cliente:\n\nYa le enviamos la cotización {numero} por este mismo requerimiento y sigue vigente.\n"
            "Si necesita algún cambio, indíquenos qué ajustar y la actualizamos.")


def texto_rechazo(numero: str, motivo: str) -> str:
    return (f"Estimado cliente:\n\nRevisamos su solicitud ({numero}) y por ahora no podemos atenderla"
            f"{': ' + motivo if motivo else ''}.\nQuedamos atentos para ayudarle en otra oportunidad.")


def texto_cotizacion(numero: str, empresa: str, total: str, validez: int) -> str:
    return (f"Estimado cliente de {empresa}:\n\nAdjuntamos la cotización {numero} por un total de USD {total} (incluye IGV).\n"
            f"La oferta es válida por {validez} días. Para aceptarla, responda este correo indicando su orden de compra"
            " y la fecha que prefiere para la visita.")


def texto_visita(numero: str, fecha: str, tecnico: str) -> str:
    return (f"Estimado cliente:\n\nConfirmamos la visita técnica de la cotización {numero} para el {fecha}, de 8:00 a 17:00.\n"
            f"Técnico asignado: {tecnico}. Le enviaremos cualquier cambio por este medio.")
