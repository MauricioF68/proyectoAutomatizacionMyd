"""Calendario de visitas técnicas.

- Siempre se genera el archivo .ics (respaldo y adjunto para el cliente).
- Con MYD_CALENDARIO=google además se crea el evento en Google Calendar.
- Idempotente: el id del evento se deriva del tenant y del número de cotización, así que reintentar no duplica.
"""
from __future__ import annotations

import hashlib
import os
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

ZONA = os.getenv("MYD_ZONA_HORARIA", "America/Lima")


def id_evento(tenant_id: str, numero: str) -> str:
    # Google exige ids en base32hex (0-9, a-v), de 5 a 1024 caracteres.
    h = hashlib.sha256(f"{tenant_id}|{numero}".encode()).hexdigest()
    return "md" + "".join(c for c in h if c in "0123456789abcdef")[:40]


def escribir_ics(ruta: Path, uid: str, titulo: str, fecha: date, descripcion: str, lugar: str,
                 hora_inicio: str = "08:00", hora_fin: str = "17:00") -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%dT%H%M%S")
    d = fecha.strftime("%Y%m%d")
    hi, hf = hora_inicio.replace(":", ""), hora_fin.replace(":", "")
    desc = descripcion.replace("\n", "\\n")
    ruta.write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//MYD Controles Industriales//Cotizador//ES\r\n"
                    f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:{sello}\r\nSUMMARY:{titulo}\r\n"
                    f"DTSTART;TZID={ZONA}:{d}T{hi}00\r\nDTEND;TZID={ZONA}:{d}T{hf}00\r\n"
                    f"DESCRIPTION:{desc}\r\nLOCATION:{lugar}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n", encoding="utf-8")
    return ruta


class Calendario(Protocol):
    nombre: str

    def crear_evento(self, tenant_id: str, numero: str, titulo: str, fecha: date, descripcion: str,
                     lugar: str = "", invitados: list[str] | None = None) -> dict: ...


class CalendarioSimulado:
    nombre = "simulado"

    def crear_evento(self, tenant_id: str, numero: str, titulo: str, fecha: date, descripcion: str,
                     lugar: str = "", invitados: list[str] | None = None) -> dict:
        return {"id": id_evento(tenant_id, numero), "enlace": "", "proveedor": self.nombre}


class CalendarioGoogle:
    nombre = "google"

    def __init__(self, servicio=None) -> None:
        if servicio is None:
            from .google_auth import servicio as crear
            servicio = crear("calendar", "v3")
        self.svc = servicio
        self.calendario_id = os.getenv("MYD_CALENDARIO_ID", "primary")
        self.hora_inicio = os.getenv("MYD_VISITA_INICIO", "08:00")
        self.hora_fin = os.getenv("MYD_VISITA_FIN", "17:00")

    def crear_evento(self, tenant_id: str, numero: str, titulo: str, fecha: date, descripcion: str,
                     lugar: str = "", invitados: list[str] | None = None) -> dict:
        from googleapiclient.errors import HttpError

        eid = id_evento(tenant_id, numero)
        cuerpo = {
            "id": eid, "summary": titulo, "description": descripcion, "location": lugar,
            "start": {"dateTime": f"{fecha.isoformat()}T{self.hora_inicio}:00", "timeZone": ZONA},
            "end": {"dateTime": f"{fecha.isoformat()}T{self.hora_fin}:00", "timeZone": ZONA},
            "attendees": [{"email": e} for e in (invitados or [])],
            "reminders": {"useDefault": True},
        }
        avisar = "all" if invitados else "none"
        try:
            ev = self.svc.events().insert(calendarId=self.calendario_id, body=cuerpo, sendUpdates=avisar).execute()
        except HttpError as e:
            if getattr(e, "status_code", None) != 409 and getattr(getattr(e, "resp", None), "status", None) != 409:
                raise
            # 409 = ya existe (reintento): se actualiza en lugar de duplicar.
            ev = self.svc.events().update(calendarId=self.calendario_id, eventId=eid, body=cuerpo,
                                          sendUpdates=avisar).execute()
        return {"id": ev["id"], "enlace": ev.get("htmlLink", ""), "proveedor": self.nombre}


_instancias: dict[str, Calendario] = {}


def get_calendario() -> Calendario:
    modo = os.getenv("MYD_CALENDARIO", "simulado").lower()
    if modo not in _instancias:
        _instancias[modo] = CalendarioGoogle() if modo == "google" else CalendarioSimulado()
    return _instancias[modo]
