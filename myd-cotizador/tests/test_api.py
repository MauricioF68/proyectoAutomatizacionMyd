"""API HTTP: login con roles, flujo completo y reportes. Sin red (correo y calendario simulados)."""
import pytest
from fastapi.testclient import TestClient

from myd.integraciones import correo as modulo_correo


@pytest.fixture
def cliente(monkeypatch):
    modulo_correo._instancias.clear()
    monkeypatch.setenv("MYD_CORREO", "simulado")
    monkeypatch.setenv("MYD_CALENDARIO", "simulado")
    monkeypatch.setenv("MYD_JWT_SECRETO", "secreto-de-pruebas-con-longitud-suficiente-0123456789")
    monkeypatch.setenv("MYD_USUARIOS_INICIALES", "admin:administrador:Clave12345,apro:aprobador:Clave12345,ventas:vendedor:Clave12345")
    from myd.api.main import app
    return TestClient(app)


def _token(c, u):
    r = c.post("/api/auth/login", json={"usuario": u, "clave": "Clave12345"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_sin_sesion_no_hay_datos(cliente):
    assert cliente.get("/api/cotizaciones").status_code == 401
    assert cliente.post("/api/auth/login", json={"usuario": "admin", "clave": "mala"}).status_code == 401


def test_vendedor_no_puede_aprobar_ni_cambiar_precios(cliente):
    v = _token(cliente, "ventas")
    r = cliente.post("/api/solicitudes", headers=v, json={"texto": "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico"})
    num = r.json()["numero"]
    assert cliente.post(f"/api/cotizaciones/{num}/revision", headers=v, json={"aprobado": True}).status_code == 403
    assert cliente.put("/api/catalogo/tarifas/MP-TAB", headers=v, json={"precio": 1, "motivo": "prueba x"}).status_code == 403


def test_flujo_completo_y_reportes(cliente):
    a = _token(cliente, "apro")
    num = cliente.post("/api/solicitudes", headers=a, json={"texto": "Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico",
                                                            "remitente": "compras@example.com"}).json()["numero"]
    r = cliente.post(f"/api/cotizaciones/{num}/revision", headers=a, json={"aprobado": True}).json()
    assert r["resultado"] == "enviada"
    det = cliente.get(f"/api/cotizaciones/{num}", headers=a).json()
    assert any(e["evento"] == "decision_humana" and e["actor"] == "apro" for e in det["eventos"])   # el aprobador es el usuario
    assert cliente.get(f"/api/cotizaciones/{num}/pdf", headers=a).headers["content-type"] == "application/pdf"
    rep = cliente.get("/api/reportes", headers=a).json()
    assert rep["totales"]["recibidas"] == 1 and rep["totales"]["enviadas"] == 1 and rep["totales"]["monto_cotizado"] == 295.0
    x = cliente.get("/api/reportes/excel", headers=a)
    assert x.status_code == 200 and x.content[:2] == b"PK"


def test_admin_cambia_tarifa_con_historial(cliente):
    ad = _token(cliente, "admin")
    assert cliente.put("/api/catalogo/tarifas/MP-TAB", headers=ad, json={"precio": "265", "motivo": "ajuste anual"}).status_code == 200
    h = cliente.get("/api/catalogo/historial", headers=ad).json()
    assert h[0]["actor"] == "admin" and h[0]["nuevo"] == "265.00"
