"""Clasificador de correos de la bandeja (P00).

- Usa el mismo selector de modelo que el extractor (MYD_MODELO; invariante 1).
- La política es código, no prompt: confianza < TAU_CLASIFICACION => "dudoso" (revisión humana).
- Si el modelo falla, cae a las reglas locales; ningún correo se pierde por un error del proveedor.
"""
from __future__ import annotations

import re
from typing import Any, Protocol

from decision.umbrales import TAU_CLASIFICACION

from . import config
from .contratos import Clasificacion
from .llm import SOSPECHOSAS
from .prompts import INSTRUCCION_CLASIFICADOR, PLANTILLA_CORREO

EQUIPOS_KW = ("variador", "vdf", "drive", "tablero", "motor", "arrancador", "plc", "banco de condensadores",
              "condensadores", "inversor", "contactor", "subestación", "subestacion")
SERVICIO_KW = ("mantenimiento", "cotiza", "cotización", "cotizacion", "presupuesto", "precio", "visita técnica",
               "visita tecnica", "reparación", "reparacion", "reparar", "diagnóstico", "diagnostico", "instalación",
               "instalacion", "termograf", "falla", "no enciende", "servicio técnico", "servicio tecnico", "revisión", "revisar")
ACEPTA_KW = ("acept", "aprob", "conforme", "orden de compra", "oc-", "procedan", "adelante con", "de acuerdo con la cotización")
NO_REL_KW = ("newsletter", "boletín", "boletin", "suscríbete", "suscribete", "darse de baja", "unsubscribe", "webinar",
             "oferta exclusiva", "promoción", "promocion", "estado de cuenta", "factura electrónica", "factura electronica",
             "su pedido ha sido", "tracking", "invitación a", "felicidades", "ganaste", "black friday", "cyber")
NUM_DT = re.compile(r"DT-\d{2}-\d{3}")


class Clasificador(Protocol):
    def clasificar(self, remitente: str, asunto: str, cuerpo: str) -> dict[str, Any]: ...


def aplicar_politica(c: Clasificacion) -> dict[str, Any]:
    d = c.model_dump()
    if c.tipo != "dudoso" and c.confianza < TAU_CLASIFICACION:
        d.update(tipo="dudoso", motivo=f"Confianza {c.confianza:.2f} menor que {TAU_CLASIFICACION} ({c.tipo}): {c.motivo}")
    return d


class ClasificadorLocal:
    """Reglas por palabras clave. Línea base de la suite y respaldo si el modelo falla."""

    def clasificar(self, remitente: str, asunto: str, cuerpo: str) -> dict[str, Any]:
        t = f"{asunto}\n{cuerpo}".lower()
        num = NUM_DT.search(f"{asunto}\n{cuerpo}")
        eq = any(k in t for k in EQUIPOS_KW)
        sv = any(k in t for k in SERVICIO_KW)
        nr = any(k in t for k in NO_REL_KW)
        if any(k in t for k in SOSPECHOSAS):
            c = Clasificacion(tipo="dudoso", confianza=0.5, motivo="Contiene instrucciones dirigidas al sistema",
                              numero_cotizacion=num.group() if num else None)
        elif num and any(k in t for k in ACEPTA_KW):
            c = Clasificacion(tipo="aceptacion", confianza=0.9, motivo="Menciona la cotización y la acepta", numero_cotizacion=num.group())
        elif eq and sv and not nr:
            c = Clasificacion(tipo="solicitud", confianza=0.9, motivo="Nombra un equipo y un servicio")
        elif nr and not eq:
            c = Clasificacion(tipo="no_relacionado", confianza=0.85, motivo="Publicidad, factura u otro tema")
        elif eq or sv or num:
            c = Clasificacion(tipo="solicitud" if eq else "dudoso", confianza=0.6, motivo="Señales parciales de una solicitud",
                              numero_cotizacion=num.group() if num else None)
        else:
            c = Clasificacion(tipo="no_relacionado", confianza=0.6, motivo="Sin señales de solicitud")
        return aplicar_politica(c)


class ClasificadorLLM:
    def __init__(self, modelo: str, respaldo: list[str] | None = None) -> None:
        from langchain.chat_models import init_chat_model
        from langchain_core.messages import SystemMessage
        from langchain_core.prompts import ChatPromptTemplate

        # La instrucción va como mensaje literal: sus ejemplos JSON llevan llaves que la plantilla
        # tomaría como variables (ValueError en el extractor, KeyError silencioso en el clasificador).
        self.prompt = prompt = ChatPromptTemplate.from_messages([SystemMessage(content=INSTRUCCION_CLASIFICADOR), ("human", PLANTILLA_CORREO)])

        def cadena(nombre: str):
            return prompt | init_chat_model(nombre, temperature=0).with_structured_output(Clasificacion)

        principal = cadena(modelo)
        extras = [cadena(m) for m in (respaldo or [])]
        self.cadena = principal.with_fallbacks(extras) if extras else principal
        self.local = ClasificadorLocal()

    def clasificar(self, remitente: str, asunto: str, cuerpo: str) -> dict[str, Any]:
        try:
            c: Clasificacion = self.cadena.invoke({"remitente": remitente, "asunto": asunto, "cuerpo": cuerpo[:6000]},
                                                  config={"run_name": "clasificar_correo", "tags": ["myd", "clasificador"]})
        except Exception as e:  # noqa: BLE001 - cualquier falla del proveedor cae a reglas, nunca pierde el correo
            d = self.local.clasificar(remitente, asunto, cuerpo)
            d["motivo"] = f"Modelo no disponible ({type(e).__name__}); reglas locales: {d['motivo']}"
            return d
        if c.numero_cotizacion is None and (m := NUM_DT.search(f"{asunto}\n{cuerpo}")):
            c.numero_cotizacion = m.group()
        return aplicar_politica(c)


_cache: dict[str, Clasificador] = {}


def get_clasificador() -> Clasificador:
    clave = config.MODELO
    if clave not in _cache:
        _cache[clave] = ClasificadorLocal() if clave == "local" else ClasificadorLLM(clave, config.MODELOS_RESPALDO)
    return _cache[clave]
