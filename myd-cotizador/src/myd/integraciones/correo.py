"""Correo entrante y saliente.

Reglas (constitución):
- Leer correos es automático; ENVIAR una cotización solo ocurre después de la aprobación humana (lo decide el grafo).
- El cuerpo del correo es dato no confiable: se pasa al extractor delimitado, nunca como instrucción.
- Cada mensaje se procesa una sola vez (registro de mensajes procesados + etiqueta en Gmail).
"""
from __future__ import annotations

import base64
import itertools
import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path
from typing import Protocol

from .. import config

# En Windows el reloj puede repetir el mismo instante en llamadas seguidas: sin el contador,
# dos correos simulados tomarían el mismo id y uno sobrescribiría al otro (orden por nombre intacto).
_SECUENCIA = itertools.count()


def _id_simulado(prefijo: str) -> str:
    return f"{prefijo}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}-{next(_SECUENCIA):06d}-{uuid.uuid4().hex[:6]}"


@dataclass
class MensajeEntrante:
    id: str
    remitente: str          # dirección de correo
    nombre: str
    asunto: str
    cuerpo: str
    hilo: str = ""          # threadId de Gmail, para responder en el mismo hilo
    message_id: str = ""    # cabecera Message-ID, para In-Reply-To
    adjuntos: list[str] = field(default_factory=list)


class Correo(Protocol):
    nombre: str

    def leer_nuevos(self, maximo: int = 10) -> list[MensajeEntrante]: ...
    def marcar_procesado(self, mensaje: MensajeEntrante, etiqueta: str = "MYD/procesado", leido: bool = True) -> None: ...
    def enviar(self, destino: str, asunto: str, cuerpo: str, adjunto: Path | None = None,
               responder_a: MensajeEntrante | dict | None = None) -> str: ...


def construir_mime(remitente: str, destino: str, asunto: str, cuerpo: str, adjunto: Path | None = None,
                   responder_a: dict | None = None) -> EmailMessage:
    m = EmailMessage()
    if remitente:
        m["From"] = remitente
    m["To"] = destino
    m["Subject"] = asunto
    if responder_a and responder_a.get("message_id"):
        m["In-Reply-To"] = responder_a["message_id"]
        m["References"] = responder_a["message_id"]
    m.set_content(cuerpo)
    if adjunto:
        m.add_attachment(Path(adjunto).read_bytes(), maintype="application", subtype="pdf", filename=Path(adjunto).name)
    return m


# ------------------------------ Simulado (sin red) -----------------------------------------

class CorreoSimulado:
    """Bandeja de prueba: lee .json/.txt de salida/bandeja_entrada/ y deja los envíos en salida/enviados/."""

    nombre = "simulado"

    def __init__(self, carpeta: Path | None = None) -> None:
        self.base = Path(carpeta or config.SALIDA)
        self.entrada = self.base / "bandeja_entrada"
        self.enviados = self.base / "enviados"
        self.entrada.mkdir(parents=True, exist_ok=True)
        self.enviados.mkdir(parents=True, exist_ok=True)

    def depositar(self, remitente: str, asunto: str, cuerpo: str, nombre: str = "") -> MensajeEntrante:
        """Simula que un cliente escribe (lo usan las pruebas y la demo)."""
        mid = _id_simulado("sim")
        msg = MensajeEntrante(id=mid, remitente=remitente, nombre=nombre, asunto=asunto, cuerpo=cuerpo,
                              hilo=mid, message_id=f"<{mid}@simulado>")
        (self.entrada / f"{mid}.json").write_text(json.dumps(asdict(msg), ensure_ascii=False), encoding="utf-8")
        return msg

    def leer_nuevos(self, maximo: int = 10) -> list[MensajeEntrante]:
        return [MensajeEntrante(**json.loads(p.read_text(encoding="utf-8")))
                for p in sorted(self.entrada.glob("*.json"))[:maximo]]

    def marcar_procesado(self, mensaje: MensajeEntrante, etiqueta: str = "MYD/procesado", leido: bool = True) -> None:
        p = self.entrada / f"{mensaje.id}.json"
        if p.exists():
            destino = self.entrada / "procesados"
            destino.mkdir(exist_ok=True)
            p.replace(destino / p.name)

    def enviar(self, destino: str, asunto: str, cuerpo: str, adjunto: Path | None = None,
               responder_a: MensajeEntrante | dict | None = None) -> str:
        ref = asdict(responder_a) if isinstance(responder_a, MensajeEntrante) else responder_a
        m = construir_mime("cotizaciones@myd.simulado", destino, asunto, cuerpo, adjunto, ref)
        mid = _id_simulado("env")
        (self.enviados / f"{mid}.eml").write_bytes(bytes(m))
        return mid


# ------------------------------ Gmail (real) -----------------------------------------------

def _texto_plano(payload: dict) -> str:
    """Extrae el texto del correo (prefiere text/plain; si solo hay HTML, quita etiquetas)."""
    def decodificar(data: str) -> str:
        return base64.urlsafe_b64decode(data.encode()).decode("utf-8", errors="replace")

    partes = [payload]
    html = ""
    while partes:
        p = partes.pop(0)
        partes.extend(p.get("parts", []) or [])
        data = (p.get("body") or {}).get("data")
        if not data:
            continue
        if p.get("mimeType") == "text/plain":
            return decodificar(data)
        if p.get("mimeType") == "text/html" and not html:
            html = re.sub(r"<[^>]+>", " ", decodificar(data))
    return re.sub(r"[ \t]+", " ", html).strip()


def _cortar_citas(texto: str) -> str:
    """Quita el historial citado ("El ... escribió:", líneas con >) para no reprocesar correos viejos."""
    lineas = []
    for linea in texto.splitlines():
        if re.match(r"^\s*(El .+escribi[óo]:|On .+wrote:|-----Original Message-----|De: )", linea):
            break
        if not linea.lstrip().startswith(">"):
            lineas.append(linea)
    return "\n".join(lineas).strip()


ETIQUETAS = ("MYD/procesado", "MYD/dudoso", "MYD/No relacionado")


class CorreoGmail:
    nombre = "gmail"

    def __init__(self, servicio=None) -> None:
        if servicio is None:
            from .google_auth import servicio as crear
            servicio = crear("gmail", "v1")
        self.svc = servicio
        self.filtro = os.getenv("MYD_GMAIL_FILTRO", "in:inbox -from:me newer_than:7d")
        self._etiquetas: dict[str, str] = {}

    def _etiqueta(self, nombre: str) -> str:
        if nombre not in self._etiquetas:
            for e in self.svc.users().labels().list(userId="me").execute().get("labels", []):
                self._etiquetas[e["name"]] = e["id"]
        if nombre not in self._etiquetas:
            self._etiquetas[nombre] = self.svc.users().labels().create(userId="me", body={"name": nombre}).execute()["id"]
        return self._etiquetas[nombre]

    def leer_nuevos(self, maximo: int = 10) -> list[MensajeEntrante]:
        excluir = " ".join(f'-label:"{e.lower().replace("/", "-").replace(" ", "-")}"' for e in ETIQUETAS)
        q = f"{self.filtro} {excluir}"
        res = self.svc.users().messages().list(userId="me", q=q, maxResults=maximo).execute()
        mensajes = []
        for ref in res.get("messages", []):
            m = self.svc.users().messages().get(userId="me", id=ref["id"], format="full").execute()
            cab = {h["name"].lower(): h["value"] for h in m["payload"].get("headers", [])}
            nombre, direccion = parseaddr(cab.get("from", ""))
            adjuntos = [p.get("filename") for p in m["payload"].get("parts", []) or [] if p.get("filename")]
            mensajes.append(MensajeEntrante(id=m["id"], remitente=direccion.lower(), nombre=nombre,
                                            asunto=cab.get("subject", ""), cuerpo=_cortar_citas(_texto_plano(m["payload"])),
                                            hilo=m.get("threadId", ""), message_id=cab.get("message-id", ""),
                                            adjuntos=adjuntos))
        return mensajes

    def marcar_procesado(self, mensaje: MensajeEntrante, etiqueta: str = "MYD/procesado", leido: bool = True) -> None:
        cuerpo = {"addLabelIds": [self._etiqueta(etiqueta)], "removeLabelIds": ["UNREAD"] if leido else []}
        self.svc.users().messages().modify(userId="me", id=mensaje.id, body=cuerpo).execute()

    def enviar(self, destino: str, asunto: str, cuerpo: str, adjunto: Path | None = None,
               responder_a: MensajeEntrante | dict | None = None) -> str:
        ref = asdict(responder_a) if isinstance(responder_a, MensajeEntrante) else (responder_a or {})
        m = construir_mime("", destino, asunto, cuerpo, adjunto, ref)
        cuerpo_api = {"raw": base64.urlsafe_b64encode(bytes(m)).decode()}
        if ref.get("hilo"):
            cuerpo_api["threadId"] = ref["hilo"]
        return self.svc.users().messages().send(userId="me", body=cuerpo_api).execute()["id"]


_instancias: dict[str, Correo] = {}


def get_correo() -> Correo:
    modo = os.getenv("MYD_CORREO", "simulado").lower()
    clave = f"{modo}:{config.SALIDA}"
    if clave not in _instancias:
        _instancias[clave] = CorreoGmail() if modo == "gmail" else CorreoSimulado()
    return _instancias[clave]
