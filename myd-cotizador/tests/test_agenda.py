"""P03: aceptación y agenda, con confirmación humana antes de crear el evento."""
from datetime import date, timedelta

import pytest

from myd import registro, servicio
from myd.graph import fecha_valida

T = "myd-guadalupe"


def _enviada(cargar):
    r = servicio.procesar_solicitud(**cargar("01_feliz.json"))
    servicio.revisar_cotizacion(r["numero"], {"aprobado": True, "aprobador": "admin"})
    return r["numero"]


def test_aceptacion_pausa_y_luego_agenda(cargar):
    num = _enviada(cargar)
    a = servicio.procesar_aceptacion(cargar("05_aceptacion.json")["texto"])
    assert a["resultado"] == "pendiente_confirmacion" and a["pendiente"] is True
    assert registro.obtener(T, num)["estado"] == "aceptada"
    c = servicio.confirmar_agenda(num, True, "admin")
    assert c["resultado"] == "agendada" and registro.obtener(T, num)["estado"] == "agendada"
    with pytest.raises(ValueError):
        servicio.confirmar_agenda(num, True, "admin")


def test_fecha_pasada_se_reemplaza():
    hoy = date(2026, 11, 30)
    f, nota = fecha_valida(date(2026, 11, 3), hoy)
    assert f >= hoy + timedelta(days=2) and nota


def test_domingo_se_mueve_a_lunes():
    f, _ = fecha_valida(date(2026, 12, 6), date(2026, 11, 30))   # 6 dic 2026 es domingo
    assert f.weekday() == 0


def test_aceptacion_sin_cotizacion():
    assert servicio.procesar_aceptacion("Aceptamos la cotización DT-26-999")["resultado"] == "sin_cotizacion"


def test_aceptacion_de_borrador_no_enviado(cargar):
    servicio.procesar_solicitud(**cargar("01_feliz.json"))
    assert servicio.procesar_aceptacion("Aceptamos DT-26-198")["resultado"] == "estado_invalido"


def test_agenda_no_confirmada(cargar):
    num = _enviada(cargar)
    servicio.procesar_aceptacion("Aceptamos la cotización DT-26-198")
    assert servicio.confirmar_agenda(num, False, "admin")["resultado"] == "agenda_rechazada"
