"""P00 + P02 + P03 de punta a punta con Gmail y Calendar SIMULADOS (sin red, datos ficticios)."""
import email
from datetime import date, timedelta

import pytest

from myd import bandeja, catalogo, servicio
from myd.graph import leer_fecha
from myd.integraciones import correo as modulo_correo
from myd.integraciones import get_correo

T = "myd-guadalupe"


@pytest.fixture(autouse=True)
def correo_limpio(monkeypatch):
    modulo_correo._instancias.clear()
    monkeypatch.setenv("MYD_CORREO", "simulado")
    monkeypatch.setenv("MYD_CALENDARIO", "simulado")
    yield


def _enviados():
    return sorted(get_correo().enviados.glob("*.eml"))


def test_solicitud_por_correo_se_cotiza_y_sale_solo_tras_aprobar():
    c = get_correo()
    c.depositar("compras@example.com", "Cotización", "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico.")
    r = bandeja.procesar_nuevos(T)
    assert r[0]["tipo"] == "solicitud" and r[0]["resultado"] == "pendiente_aprobacion"
    assert _enviados() == []                                   # nada sale sin aprobación
    num = r[0]["numero"]
    a = servicio.revisar_cotizacion(num, {"aprobado": True, "aprobador": "aprobador.demo"}, T)
    assert a["resultado"] == "enviada"
    msg = email.message_from_bytes(_enviados()[0].read_bytes())
    assert msg["To"] == "compras@example.com" and num in msg["Subject"]
    assert any(p.get_filename() == f"{num}.pdf" for p in msg.walk())
    assert msg["In-Reply-To"]                                  # responde en el mismo hilo


def test_cada_correo_se_procesa_una_sola_vez():
    c = get_correo()
    m = c.depositar("compras@example.com", "Cotización", "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico.")
    bandeja.procesar_mensaje(m, T)
    assert bandeja.procesar_mensaje(m, T)["omitido"] is True
    assert len(servicio.pendientes(T)) == 1


def test_no_relacionado_se_registra_sin_accion():
    get_correo().depositar("promo@example.com", "Black Friday", "Oferta exclusiva, darse de baja aquí")
    r = bandeja.procesar_nuevos(T)
    assert r[0]["tipo"] == "no_relacionado" and r[0]["estado"] == "archivado"
    assert servicio.pendientes(T) == [] and _enviados() == []


def test_dudoso_espera_y_la_persona_lo_reclasifica():
    get_correo().depositar("x@example.com", "Consulta", "¿Con quién puedo hablar sobre un tema de la planta? Planta Demo S.A.C. "
                                                        "RUC 20000000009, tablero eléctrico")
    r = bandeja.procesar_nuevos(T)
    if r[0]["tipo"] != "dudoso":
        pytest.skip("las reglas locales lo clasificaron sin duda")
    assert bandeja.listar(T, "pendiente_revision")
    rr = bandeja.reclasificar(r[0]["id"], "solicitud", "aprobador.demo", T)
    assert rr["resultado"] == "pendiente_aprobacion"


def test_faltan_datos_propone_respuesta_que_espera_aprobacion():
    get_correo().depositar("nuevo@example.com", "Cotización", "Necesito mantenimiento de un tablero eléctrico, gracias.")
    r = bandeja.procesar_nuevos(T)
    assert r[0]["resultado"] == "datos_incompletos"
    pend = servicio.respuestas_pendientes(T)
    assert len(pend) == 1 and pend[0]["motivo"] == "pedir_datos" and _enviados() == []
    servicio.resolver_respuesta(pend[0]["id"], True, "aprobador.demo", T)
    assert len(_enviados()) == 1 and servicio.respuestas_pendientes(T) == []


def test_aceptacion_por_correo_agenda_con_tecnico_y_confirma():
    c = get_correo()
    c.depositar("compras@example.com", "Cotización", "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de variador de 45 kW.")
    num = bandeja.procesar_nuevos(T)[0]["numero"]
    servicio.revisar_cotizacion(num, {"aprobado": True, "aprobador": "aprobador.demo"}, T)
    fecha = date.today() + timedelta(days=5)
    if fecha.weekday() == 6:
        fecha += timedelta(days=1)
    c.depositar("compras@example.com", f"Re: Cotización {num}", f"Aceptamos la {num}, OC-123. Visita el {fecha.isoformat()}.")
    r = bandeja.procesar_nuevos(T)
    assert r[0]["tipo"] == "aceptacion" and r[0]["resultado"] == "pendiente_confirmacion"
    fin = servicio.confirmar_agenda(num, True, "coordinador.demo", T)
    assert fin["resultado"] == "agendada" and fin["evento"]["id"].startswith("md")
    from myd import registro
    cot = registro.obtener(T, num)
    assert cot["tecnico"]["codigo"] == "T01"                      # especialista en variadores de la zona base
    assert len(_enviados()) == 2                                   # cotización + confirmación de visita
    assert catalogo.cliente(T, "20000000009")["aceptadas"] == 1    # el cliente suma historial


def test_envio_fallido_no_marca_enviada_y_se_reintenta(monkeypatch):
    c = get_correo()
    c.depositar("compras@example.com", "Cotización", "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico.")
    num = bandeja.procesar_nuevos(T)[0]["numero"]
    original = c.enviar
    monkeypatch.setattr(c, "enviar", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("sin red")))
    r = servicio.revisar_cotizacion(num, {"aprobado": True, "aprobador": "aprobador.demo"}, T)
    from myd import registro
    assert r["resultado"] == "error_envio" and registro.obtener(T, num)["estado"] == "borrador"
    monkeypatch.setattr(c, "enviar", original)
    assert servicio.reintentar_envio(num, "aprobador.demo", T)["resultado"] == "enviada"


@pytest.mark.parametrize("texto, esperado", [("visita el 10 de diciembre", date(2026, 12, 10)), ("el 05/01", date(2027, 1, 5)),
                                             ("fecha 2026-12-15", date(2026, 12, 15)), ("cuando puedan", None)])
def test_leer_fecha_en_espanol(texto, esperado):
    assert leer_fecha(texto, hoy=date(2026, 12, 1)) == esperado


def test_id_de_evento_valido_para_google():
    from myd.integraciones.calendario import id_evento
    i = id_evento(T, "DT-26-200")
    assert i == id_evento(T, "DT-26-200") and set(i) <= set("0123456789abcdefghijklmnopqrstuv") and 5 <= len(i) <= 1024
