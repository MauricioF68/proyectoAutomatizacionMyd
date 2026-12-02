"""Puerta de calidad 1: la aritmética es determinista y respeta la cantidad."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from myd.contratos import Extraccion, Totales
from myd.llm import ExtractorLocal
from myd.pricing import alertas_precio, calcular


def test_calculo_coincide_con_cotizacion_real():
    t = calcular([{"precio_venta": 1260, "cantidad": 1}, {"precio_venta": 200, "cantidad": 1}], 0.18)
    assert (t["subtotal"], t["igv"], t["total"]) == (Decimal("1460.00"), Decimal("262.80"), Decimal("1722.80"))


def test_calculo_multiplica_por_cantidad():
    t = calcular([{"precio_venta": 1600, "cantidad": 2}, {"precio_venta": 250, "cantidad": 3}], 0.18)
    assert t["total"] == Decimal("4661.00")


def test_extractor_lee_cantidades():
    ext = ExtractorLocal().extract("Planta Demo S.A.C. RUC 20000000009: dos variadores de 150 HP y tres tableros")
    cant = {i["equipo"]: i["cantidad"] for i in ext["items"]}
    assert cant == {"variador": 2, "tablero": 3}


def test_alerta_precio_distinto_de_lista():
    assert alertas_precio([{"id": "MP-TAB", "precio_venta": 200, "precio_lista": 250}])
    assert not alertas_precio([{"id": "MP-TAB", "precio_venta": 250, "precio_lista": 250}])


def test_contrato_totales_rechaza_incoherencia():
    with pytest.raises(ValidationError):
        Totales(subtotal=Decimal("100"), igv=Decimal("18"), total=Decimal("120"))


def test_contrato_obra_nunca_con_confianza_alta():
    e = Extraccion(es_obra=True, confianza=0.99)
    assert e.confianza <= 0.5


def test_contrato_ruc_invalido_se_descarta():
    assert Extraccion(ruc="123", es_obra=False, confianza=0.9).ruc is None
