import json, pathlib
from decimal import Decimal
from myd.graph import procesar
from myd import flujo, registro
from myd.pricing import calcular, alertas_precio

P = pathlib.Path(__file__).resolve().parents[1] / "data" / "pruebas"
cargar = lambda n: json.loads((P / n).read_text(encoding="utf-8"))


def test_calculo_coincide_con_cotizacion_real():
    t = calcular([{"precio_venta": 1260, "cantidad": 1}, {"precio_venta": 200, "cantidad": 1}], 0.18)
    assert (t["subtotal"], t["igv"], t["total"]) == (Decimal("1460.00"), Decimal("262.80"), Decimal("1722.80"))


def test_alerta_precio_distinto_de_lista():
    assert alertas_precio([{"id": "MP-TAB", "precio_venta": 200, "precio_lista": 250}])


def test_feliz():
    r = procesar(**{k: v for k, v in cargar("01_feliz.json").items()})
    assert r["resultado"] == "pendiente_aprobacion" and r["numero"] == "DT-26-198"
    assert r["totales"]["total"] == Decimal("1781.80")


def test_datos_incompletos():
    assert procesar(**cargar("02_datos_incompletos.json"))["resultado"] == "datos_incompletos"


def test_duplicado():
    procesar(**cargar("01_feliz.json"))
    assert procesar(**cargar("03_duplicado.json"))["resultado"] == "duplicado"


def test_obra_escala_sin_calcular():
    r = procesar(**cargar("04_obra_grande.json"))
    assert r["resultado"] == "escalada" and not r.get("totales")


def test_aprobar_y_aceptar():
    r = procesar(**cargar("01_feliz.json"))
    pdf = flujo.aprobar(r["numero"])
    assert pdf.exists()
    a = flujo.procesar_aceptacion(cargar("05_aceptacion.json")["texto"])
    assert a["resultado"] == "agendada" and registro.obtener("DT-26-198")["estado"] == "aprobada_cliente"


def test_no_se_aprueba_dos_veces():
    r = procesar(**cargar("01_feliz.json")); flujo.aprobar(r["numero"])
    try:
        flujo.aprobar(r["numero"]); assert False
    except ValueError:
        pass
