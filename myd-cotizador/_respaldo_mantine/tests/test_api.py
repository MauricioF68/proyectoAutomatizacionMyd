"""API HTTP (iteración 3): autenticación, roles, aislamiento por tenant y flujo completo. Datos ficticios."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from myd import reportes
from myd.api import auth
from myd.api.main import app

TEXTO = "Hola, soy de Industrias Demo SAC, RUC 20123456789. Necesito mantenimiento preventivo de 2 variadores de 45 kW."
CLAVE = "clave-de-prueba-123"


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setenv("MYD_API_SECRETO", "secreto-solo-para-pruebas-0123456789abcdef")
    auth.crear_usuario("vendedora", CLAVE, "vendedor", "myd-guadalupe")
    auth.crear_usuario("jefe", CLAVE, "aprobador", "myd-guadalupe")
    auth.crear_usuario("jefe-trujillo", CLAVE, "aprobador", "myd-trujillo")
    return TestClient(app)


def _h(cli, usuario):
    r = cli.post("/api/login", json={"usuario": usuario, "clave": CLAVE})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _proxima_fecha_valida():
    f = date.today() + timedelta(days=3)
    return f + timedelta(days=1) if f.weekday() == 6 else f


def test_sin_token_401_y_clave_mala_401(cli):
    assert cli.get("/api/cotizaciones").status_code == 401
    assert cli.get("/api/cotizaciones", headers={"Authorization": "Bearer basura"}).status_code == 401
    assert cli.post("/api/login", json={"usuario": "jefe", "clave": "incorrecta"}).status_code == 401


def test_contrasena_no_se_guarda_en_texto_plano(cli):
    from myd import registro
    with registro.conexion() as cx:
        f = cx.execute("SELECT * FROM usuarios WHERE usuario='jefe'").fetchone()
    assert CLAVE not in (f["hash"] + f["sal"])


def test_flujo_completo_por_api(cli):
    hv, ha = _h(cli, "vendedora"), _h(cli, "jefe")
    r = cli.post("/api/solicitudes", json={"texto": TEXTO, "canal": "correo"}, headers=hv).json()
    assert r["resultado"] == "pendiente_aprobacion" and r["totales"]["total"] == "2973.60"
    num = r["numero"]
    assert [c["numero"] for c in cli.get("/api/pendientes", headers=hv).json()] == [num]

    # La vendedora no puede aprobar (rol), el jefe sí; el aprobador registrado es el usuario del token.
    assert cli.post(f"/api/cotizaciones/{num}/revision", json={"aprobado": True}, headers=hv).status_code == 403
    r = cli.post(f"/api/cotizaciones/{num}/revision", json={"aprobado": True, "aprobador": "intruso"}, headers=ha).json()
    assert r["resultado"] == "enviada"
    eventos = cli.get(f"/api/cotizaciones/{num}", headers=ha).json()["eventos"]
    assert any(e["evento"] == "estado_enviada" and e["actor"] == "jefe" for e in eventos)
    assert cli.get(f"/api/cotizaciones/{num}/pdf", headers=hv).headers["content-type"] == "application/pdf"

    # Aprobar dos veces no reenvía (idempotencia): la API responde 409 con el motivo.
    assert cli.post(f"/api/cotizaciones/{num}/revision", json={"aprobado": True}, headers=ha).status_code == 409

    f = _proxima_fecha_valida()
    r = cli.post("/api/aceptaciones", json={"texto": f"Aceptamos {num}, OC-1001. Visita el {f.isoformat()}."}, headers=hv).json()
    assert r["resultado"] == "pendiente_confirmacion"
    assert cli.get("/api/agenda", headers=hv).json()[0]["fecha_visita"] == f.isoformat()
    r = cli.post(f"/api/cotizaciones/{num}/agenda", json={"aprobado": True, "fecha": f.isoformat()}, headers=ha).json()
    assert r["resultado"] == "agendada"


def test_tenant_sale_del_token(cli):
    hv, ht = _h(cli, "vendedora"), _h(cli, "jefe-trujillo")
    num = cli.post("/api/solicitudes", json={"texto": TEXTO}, headers=hv).json()["numero"]
    assert cli.get("/api/cotizaciones", headers=ht).json() == []
    assert cli.get(f"/api/cotizaciones/{num}", headers=ht).status_code == 404
    assert cli.post(f"/api/cotizaciones/{num}/revision", json={"aprobado": True}, headers=ht).status_code == 409


def test_reportes_por_api_requieren_aprobador(cli):
    hv, ha = _h(cli, "vendedora"), _h(cli, "jefe")
    assert cli.get("/api/reportes/resumen", headers=hv).status_code == 403
    cli.post("/api/solicitudes", json={"texto": TEXTO}, headers=hv)
    r = cli.get("/api/reportes/resumen", headers=ha).json()
    assert r["kpis"]["recibidas"] == 1 and r["kpis"]["pendientes"] == 1
    csv = cli.get("/api/reportes/cotizaciones.csv", headers=ha)
    assert csv.status_code == 200 and "DT-26-" in csv.text


def test_reportes_cuentan_aprobadas_rechazadas_y_escaladas(cargar):
    from myd import servicio
    t = "myd-guadalupe"
    a = servicio.procesar_solicitud(TEXTO, "correo", t)
    servicio.revisar_cotizacion(a["numero"], {"aprobado": True, "aprobador": "jefe"}, t)
    b = servicio.procesar_solicitud(**cargar("01_feliz.json"))
    servicio.revisar_cotizacion(b["numero"], {"aprobado": False, "aprobador": "jefe", "feedback": "cliente desistió"}, t)
    servicio.procesar_solicitud(**cargar("04_obra_grande.json"))
    servicio.procesar_solicitud(**cargar("02_datos_incompletos.json"))

    k = reportes.resumen(t)["kpis"]
    assert (k["recibidas"], k["cotizadas"], k["aprobadas"], k["rechazadas"]) == (4, 2, 1, 1)
    assert k["escaladas"] == 1 and k["datos_incompletos"] == 1
    assert k["tasa_aprobacion"] == 50.0
    assert k["monto_aprobado"] == "2973.60" and k["ticket_promedio"] == "2973.60"
    assert reportes.resumen("myd-trujillo")["kpis"]["recibidas"] == 0
    hoy = date.today().isoformat()
    assert reportes.resumen(t, desde=hoy, hasta=hoy)["kpis"]["recibidas"] == 4
    assert reportes.resumen(t, hasta="2000-01-01")["kpis"]["recibidas"] == 0
