"""La API de la versión 1 (myd.flujo) sigue funcionando sobre el grafo nuevo."""
from myd import flujo, servicio


def test_api_v1_aprobar(cargar):
    r = servicio.procesar_solicitud(**cargar("01_feliz.json"))
    assert flujo.aprobar(r["numero"]).exists()
    assert flujo.procesar_aceptacion(cargar("05_aceptacion.json")["texto"])["resultado"] == "pendiente_confirmacion"
