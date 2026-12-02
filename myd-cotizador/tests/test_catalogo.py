"""Base de datos de cotización y motor de precios (iteración 3, F1).

Cada monto esperado está calculado a mano en el comentario: la prueba no copia la salida del código.
"""
from decimal import Decimal

import pytest

from myd import catalogo, servicio
from myd.contratos import Linea
from myd.pricing import buscar_paquete, cargar_catalogo, margen

T = "myd-guadalupe"


def test_semilla_se_carga_sola_y_por_tenant():
    cat = cargar_catalogo(T)
    assert len(cat["paquetes"]) == 28 and {e["codigo"] for e in cat["equipos"]} >= {"variador", "tablero", "motor", "plc"}
    otro = cargar_catalogo("otro-tenant")
    catalogo.actualizar_tarifa(T, "MP-TAB", "260", actor="admin", motivo="ajuste anual de prueba")
    assert next(p for p in cargar_catalogo("otro-tenant")["paquetes"] if p["id"] == "MP-TAB")["precio_lista"] == 250.0
    assert len(otro["paquetes"]) == 28


@pytest.mark.parametrize("pot, rango", [("10kw", "R1"), ("15kw", "R1"), ("45kw", "R2"), ("75kw", "R3"), ("150hp", "R4"), ("200kw", "R5")])
def test_rango_de_potencia(pot, rango):
    # 150 HP = 111.86 kW -> tramo 75 a 132 kW
    assert catalogo.rango_de("variador", pot, cargar_catalogo(T)) == rango


def test_potencia_fuera_de_tramos_no_tiene_tarifa():
    assert buscar_paquete({"equipo": "variador", "servicio": "preventivo", "potencia": "400kw"}, cargar_catalogo(T)) is None


def test_combinacion_inexistente_escala():
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Instalación de tablero eléctrico nuevo")
    assert r["resultado"] == "escalada"


def test_recargo_por_urgencia_y_revision():
    # Correctivo de variador 320; urgencia 30 % = 96.00 => 416.00 + IGV 74.88 = 490.88
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Variador con falla, correctivo urgente, parada de planta")
    assert r["totales"]["total"] == "490.88"
    assert r["decision"] == "BORRADOR_REVISION" and "recargo" in r["motivo"]
    assert [l["tipo"] for l in r["lineas"]] == ["servicio", "recargo"]


def test_traslado_por_zona():
    # Tablero 250 + traslado a Trujillo 90 = 340 + IGV 61.20 = 401.20
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico en Trujillo")
    assert r["totales"]["total"] == "401.20" and "traslado" in r["motivo"]


def test_fuera_de_cobertura_escala():
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tablero eléctrico en Lima")
    assert r["resultado"] == "escalada" and "cobertura" in r["motivo"]


def test_descuento_volumen_y_cliente_frecuente_con_tope():
    # Cliente semilla con 5 aceptadas (frecuente, 5 %) + 6 tableros (volumen 10 %) = 15 % (justo el tope)
    # 6 × 250 = 1500; descuento 225.00 => 1275.00 + IGV 229.50 = 1504.50
    r = servicio.procesar_solicitud("Agroindustrial Valle Demo S.A.C. RUC 20610000001. Mantenimiento de seis tableros")
    assert r["totales"]["total"] == "1504.50"
    desc = next(l for l in r["lineas"] if l["tipo"] == "descuento")
    assert Decimal(desc["precio_venta"]) == Decimal("-225.00")


def test_margen_bajo_genera_alerta_y_revision():
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Mantenimiento de variador de 45 kW")
    assert r["decision"] == "BORRADOR_RAPIDO"
    # El aprobador baja el precio a 1000 (costo 820): margen 18 % < 25 % => alerta
    r2 = servicio.revisar_cotizacion(r["numero"], {"aprobado": False, "aprobador": "admin", "precios": {"MP-VF-R2": "1000"}})
    assert any("Margen" in a for a in r2["alertas"])


def test_ajuste_recalcula_recargos_y_descuentos():
    # 3 tableros: 750, desc 5 % = 37.50. El aprobador baja a 200 c/u: 600, desc 30.00 => 570 + IGV 102.60 = 672.60
    r = servicio.procesar_solicitud("Planta Demo S.A.C. RUC 20000000009. Mantenimiento de tres tableros")
    r2 = servicio.revisar_cotizacion(r["numero"], {"aprobado": False, "aprobador": "admin", "precios": {"MP-TAB": "200"}})
    assert r2["totales"]["total"] == "672.60"


def test_precio_solo_cambia_con_motivo_y_queda_en_historial():
    with pytest.raises(ValueError):
        catalogo.actualizar_tarifa(T, "MP-TAB", "260", actor="admin", motivo="")
    catalogo.actualizar_tarifa(T, "MP-TAB", "260", actor="admin", motivo="ajuste anual de prueba")
    h = catalogo.historial(T, "MP-TAB")
    assert h[0]["anterior"] == "250" and h[0]["nuevo"] == "260.00" and h[0]["actor"] == "admin"


def test_contrato_linea_signos():
    with pytest.raises(ValueError):
        Linea(id="DESC", nombre="x", incluye=[], cantidad=1, precio_lista=10, precio_venta=10, tipo="descuento")
    with pytest.raises(ValueError):
        Linea(id="X", nombre="x", incluye=[], cantidad=1, precio_lista=0, precio_venta=0)


def test_margen_no_cuenta_traslado():
    lineas = [{"precio_venta": "100", "cantidad": 1, "costo": "60", "tipo": "servicio"},
              {"precio_venta": "90", "cantidad": 1, "costo": "0", "tipo": "traslado"}]
    assert margen(lineas) == Decimal("0.4000")


def test_extractor_nuevos_equipos_y_banderas():
    from myd.llm import ExtractorLocal
    e = ExtractorLocal().extract("Planta Demo S.A.C. RUC 20000000009. Urgente: diagnóstico del PLC y megado de motores en Chiclayo, fin de semana")
    assert {i["equipo"] for i in e["items"]} == {"plc", "motor"}
    assert e["urgente"] and e["fuera_horario"] and e["ciudad"] == "chiclayo"
