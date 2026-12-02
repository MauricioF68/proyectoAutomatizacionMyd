"""Bandeja de solicitudes (/api/bandeja): estados de negocio, pestañas, contadores, completar datos y rebotes.

Correo y calendario simulados, datos ficticios (invariante 7). Nada sale sin aprobación (invariante 14).
"""
import pytest
from fastapi.testclient import TestClient

from myd import bandeja
from myd.integraciones import correo as modulo_correo
from myd.integraciones import get_correo

T = "myd-guadalupe"
TABLERO = "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico."


@pytest.fixture
def cliente(monkeypatch):
    modulo_correo._instancias.clear()
    monkeypatch.setenv("MYD_CORREO", "simulado")
    monkeypatch.setenv("MYD_CALENDARIO", "simulado")
    monkeypatch.setenv("MYD_JWT_SECRETO", "secreto-de-pruebas-con-longitud-suficiente-0123456789")
    monkeypatch.setenv("MYD_USUARIOS_INICIALES", "admin:administrador:Clave12345,apro:aprobador:Clave12345,ventas:vendedor:Clave12345")
    from myd.api.main import app
    return TestClient(app)


def _h(c, u):
    return {"Authorization": f"Bearer {c.post('/api/auth/login', json={'usuario': u, 'clave': 'Clave12345'}).json()['token']}"}


def _enviados():
    return list(get_correo().enviados.glob("*.eml"))


def _cargar():
    c = get_correo()
    c.depositar("compras@example.com", "Cotización tablero", TABLERO)
    c.depositar("nuevo@example.com", "Consulta precio", "Necesito mantenimiento de un tablero eléctrico, gracias.")
    c.depositar("promo@example.com", "Black Friday", "Oferta exclusiva, darse de baja aquí")
    c.depositar("mailer-daemon@googlemail.com", "Delivery Status Notification (Failure)",
                "Address not found. Your message wasn't delivered to tecnico9@example.com because the address couldn't be found.")
    return bandeja.procesar_nuevos(T, maximo=10)


def test_pestanas_estados_y_contadores(cliente):
    _cargar()
    h = _h(cliente, "apro")
    r = cliente.get("/api/bandeja", headers=h).json()
    estados = {c["asunto"]: c["estado"] for c in r["casos"]}
    assert estados == {"Cotización tablero": "por_aprobar", "Consulta precio": "falta_informacion"}
    assert r["contadores"]["solicitudes"] == 2 and r["contadores"]["archivados"] == 2
    tablero = next(c for c in r["casos"] if c["estado"] == "por_aprobar")
    assert tablero["numero"] and tablero["total"] and "tablero" in tablero["pedido"]
    assert "confianza" not in tablero                        # solo el administrador ve la confianza del modelo
    arch = cliente.get("/api/bandeja?pestana=archivados", headers=h).json()["casos"]
    rebote = next(c for c in arch if c["estado"] == "rebote")
    assert rebote["no_entregado_a"] == ["tecnico9@example.com"]
    assert "confianza" in cliente.get("/api/bandeja", headers=_h(cliente, "admin")).json()["casos"][0]
    assert _enviados() == []


def test_detalle_con_cotizacion_respuesta_y_trazabilidad(cliente):
    _cargar()
    h = _h(cliente, "apro")
    casos = cliente.get("/api/bandeja", headers=h).json()["casos"]
    tab = cliente.get(f"/api/bandeja/{next(c['id'] for c in casos if c['estado'] == 'por_aprobar')}", headers=h).json()
    assert tab["cuerpo"].startswith("Planta Demo") and tab["cotizacion"]["lineas"] and tab["entendido"]["ruc"] == "20000000009"
    assert {e["evento"] for e in tab["eventos"]} >= {"correo_clasificado", "cotizacion_borrador"}
    falta = cliente.get(f"/api/bandeja/{next(c['id'] for c in casos if c['estado'] == 'falta_informacion')}", headers=h).json()
    assert falta["respuesta"]["motivo"] == "pedir_datos" and falta["cotizacion"] is None


def test_cambio_de_precio_exige_motivo(cliente):
    _cargar()
    h = _h(cliente, "apro")
    caso = next(c for c in cliente.get("/api/bandeja", headers=h).json()["casos"] if c["estado"] == "por_aprobar")
    det = cliente.get(f"/api/bandeja/{caso['id']}", headers=h).json()
    linea = det["cotizacion"]["lineas"][0]["id"]
    r = cliente.post(f"/api/cotizaciones/{caso['numero']}/revision", headers=h, json={"aprobado": False, "precios": {linea: "250"}})
    assert r.status_code == 400
    r = cliente.post(f"/api/cotizaciones/{caso['numero']}/revision", headers=h,
                     json={"aprobado": False, "precios": {linea: "250"}, "feedback": "cliente frecuente"})
    assert r.status_code == 200 and _enviados() == []


def test_completar_datos_cotiza_y_descarta_el_pedido_de_datos(cliente):
    _cargar()
    h = _h(cliente, "apro")
    falta = next(c for c in cliente.get("/api/bandeja", headers=h).json()["casos"] if c["estado"] == "falta_informacion")
    datos = {"empresa": "Nuevo Cliente Demo S.A.C.", "ruc": "20610000099", "ciudad": "pacasmayo",
             "items": [{"equipo": "tablero", "servicio": "preventivo", "cantidad": 2}]}
    r = cliente.post(f"/api/bandeja/{falta['id']}/completar", headers=h, json=datos).json()
    assert r["resultado"] == "pendiente_aprobacion" and r["numero"]
    det = cliente.get(f"/api/bandeja/{falta['id']}", headers=h).json()
    assert det["estado"] == "por_aprobar" and det["respuesta"] is None
    assert any(e["evento"] == "datos_corregidos" and e["actor"] == "apro" for e in det["eventos"])
    assert _enviados() == []                                   # sigue esperando aprobación humana


def test_vendedor_no_cierra_casos_y_atendido_cierra_el_caso(cliente):
    _cargar()
    h = _h(cliente, "apro")
    falta = next(c for c in cliente.get("/api/bandeja", headers=h).json()["casos"] if c["estado"] == "falta_informacion")
    v = _h(cliente, "ventas")
    assert cliente.post(f"/api/bandeja/{falta['id']}/atendido", headers=v, json={"nota": "x por teléfono"}).status_code == 403
    assert cliente.post(f"/api/bandeja/{falta['id']}/atendido", headers=h, json={"nota": "Se llamó al cliente"}).status_code == 200
    assert all(c["id"] != falta["id"] for c in cliente.get("/api/bandeja", headers=h).json()["casos"])
