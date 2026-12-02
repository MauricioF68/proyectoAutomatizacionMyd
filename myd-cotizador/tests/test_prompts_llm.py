"""Las instrucciones del sistema traen ejemplos JSON con llaves: no deben leerse como variables de plantilla.

Antes del arreglo, con un modelo real (MYD_MODELO distinto de "local") el extractor fallaba al construirse
(ValueError) y el clasificador caía siempre a reglas locales (KeyError '"tipo"').
"""
import pytest
from langchain_core.runnables import RunnableLambda


class _ModeloFalso:
    def __init__(self, salida):
        self.salida = salida

    def with_structured_output(self, _esquema):
        return RunnableLambda(lambda _mensajes: self.salida)


@pytest.fixture
def modelo_falso(monkeypatch):
    import langchain.chat_models as cm

    def instalar(salida):
        monkeypatch.setattr(cm, "init_chat_model", lambda *a, **k: _ModeloFalso(salida))
    return instalar


def test_extractor_llm_construye_y_delimita(modelo_falso):
    from myd.llm import Extraccion, ExtractorLLM
    modelo_falso(Extraccion(empresa="Demo S.A.C.", ruc="20610000011", items=[], es_obra=False, confianza=0.9))
    ext = ExtractorLLM("proveedor:falso")
    assert ext.prompt.input_variables == ["texto"]
    msgs = ext.prompt.format_messages(texto="Mantenimiento de {llaves} 2 variadores")
    assert '"empresa"' in msgs[0].content and "<solicitud>" in msgs[1].content
    d = ext.extract("Mantenimiento de 2 variadores")
    assert d["empresa"] == "Demo S.A.C." and "Modelo no disponible" not in (d.get("observaciones") or "")


def test_clasificador_llm_usa_el_modelo(modelo_falso):
    from myd.clasificador import Clasificacion, ClasificadorLLM
    modelo_falso(Clasificacion(tipo="solicitud", confianza=0.93, motivo="modelo"))
    cl = ClasificadorLLM("proveedor:falso")
    assert sorted(cl.prompt.input_variables) == ["asunto", "cuerpo", "remitente"]
    d = cl.clasificar("cliente@example.com", "Cotización", "Mantenimiento de 2 variadores de 45 kW")
    assert "Modelo no disponible" not in d["motivo"]
