"""Clases reales de Gmail y Calendar contra un servicio de Google FALSO (sin red, sin credenciales).

Verifica que se llamen las APIs correctas con los datos correctos: hilo, etiquetas, adjunto, id de evento, 409.
"""
import base64
import email

from myd.integraciones.calendario import CalendarioGoogle, id_evento
from myd.integraciones.correo import CorreoGmail, MensajeEntrante


class Llamada:
    def __init__(self, registro, nombre, respuesta):
        self.registro, self.nombre, self.respuesta = registro, nombre, respuesta

    def __call__(self, **kw):
        self.registro.append((self.nombre, kw))
        return self

    def execute(self):
        r = self.respuesta
        if isinstance(r, Exception):
            raise r
        return r(self.registro[-1][1]) if callable(r) else r


class Falso:
    """Imita svc.users().messages().send(...).execute() y similares."""

    def __init__(self, respuestas):
        self.llamadas, self.respuestas, self.ruta = [], respuestas, []

    def __getattr__(self, nombre):
        ruta = [*self.ruta, nombre]
        clave = ".".join(ruta)
        if clave in self.respuestas:
            return Llamada(self.llamadas, clave, self.respuestas[clave])
        hijo = Falso(self.respuestas)
        hijo.llamadas, hijo.ruta = self.llamadas, ruta
        return lambda **kw: hijo


def test_gmail_lee_texto_y_excluye_etiquetas():
    cuerpo = base64.urlsafe_b64encode("Necesito mantenimiento de variador\n\nEl lun escribió:\n> viejo".encode()).decode()
    svc = Falso({"users.messages.list": {"messages": [{"id": "abc"}]},
                 "users.messages.get": {"id": "abc", "threadId": "h1", "payload": {
                     "headers": [{"name": "From", "value": "Compras <Compras@Example.com>"}, {"name": "Subject", "value": "Cotizar"},
                                 {"name": "Message-ID", "value": "<m1@x>"}],
                     "mimeType": "text/plain", "body": {"data": cuerpo}}}})
    msgs = CorreoGmail(svc).leer_nuevos()
    assert msgs[0].remitente == "compras@example.com" and msgs[0].cuerpo == "Necesito mantenimiento de variador"
    q = next(kw for n, kw in svc.llamadas if n == "users.messages.list")["q"]
    assert '-label:"myd-procesado"' in q and '-label:"myd-no-relacionado"' in q


def test_gmail_envia_en_el_hilo_con_pdf(tmp_path):
    pdf = tmp_path / "DT-26-200.pdf"
    pdf.write_bytes(b"%PDF-1.4 prueba")
    svc = Falso({"users.messages.send": {"id": "enviado1"}})
    ref = MensajeEntrante(id="abc", remitente="c@example.com", nombre="", asunto="", cuerpo="", hilo="h1", message_id="<m1@x>")
    assert CorreoGmail(svc).enviar("c@example.com", "Cotización DT-26-200", "Adjunto", pdf, ref) == "enviado1"
    body = svc.llamadas[-1][1]["body"]
    assert body["threadId"] == "h1"
    m = email.message_from_bytes(base64.urlsafe_b64decode(body["raw"]))
    assert m["In-Reply-To"] == "<m1@x>" and any(p.get_filename() == "DT-26-200.pdf" for p in m.walk())


def test_gmail_crea_etiqueta_si_no_existe():
    svc = Falso({"users.labels.list": {"labels": []}, "users.labels.create": {"id": "L9"}, "users.messages.modify": {}})
    m = MensajeEntrante(id="abc", remitente="", nombre="", asunto="", cuerpo="")
    CorreoGmail(svc).marcar_procesado(m, "MYD/No relacionado", leido=False)
    mod = next(kw for n, kw in svc.llamadas if n == "users.messages.modify")
    assert mod["body"] == {"addLabelIds": ["L9"], "removeLabelIds": []}


def test_calendar_crea_evento_con_id_fijo_e_invitado():
    from datetime import date
    svc = Falso({"events.insert": lambda kw: {"id": kw["body"]["id"], "htmlLink": "https://calendar/x"}})
    ev = CalendarioGoogle(svc).crear_evento("t1", "DT-26-200", "Visita", date(2026, 12, 10), "desc", "Planta", ["tec@example.com"])
    kw = svc.llamadas[-1][1]
    assert ev["id"] == id_evento("t1", "DT-26-200") and kw["sendUpdates"] == "all"
    assert kw["body"]["start"]["dateTime"] == "2026-12-10T08:00:00" and kw["body"]["attendees"] == [{"email": "tec@example.com"}]


def test_calendar_reintento_actualiza_en_vez_de_duplicar():
    from datetime import date

    from googleapiclient.errors import HttpError

    class R:
        status, reason = 409, "Conflict"

    svc = Falso({"events.insert": HttpError(R(), b"duplicate"), "events.update": {"id": "md1", "htmlLink": ""}})
    ev = CalendarioGoogle(svc).crear_evento("t1", "DT-26-200", "Visita", date(2026, 12, 10), "desc")
    assert ev["id"] == "md1" and [n for n, _ in svc.llamadas] == ["events.insert", "events.update"]
