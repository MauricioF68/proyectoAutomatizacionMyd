"""Único punto donde se instancia un modelo (invariante 1).

- MYD_MODELO=local  -> ExtractorLocal: determinista, sin red. Se usa en pruebas, en la suite
  de evaluación como línea base y como respaldo cuando no hay clave.
- MYD_MODELO=<proveedor:modelo> -> ExtractorLLM: LangChain (LCEL) con salida estructurada,
  temperatura 0 y modelos de respaldo con .with_fallbacks() ante errores 429/503.
"""
from __future__ import annotations

import re
from typing import Any, Protocol

from . import config
from .contratos import Extraccion
from .prompts import INSTRUCCION_EXTRACTOR, PLANTILLA_SOLICITUD

OBRA_KW = ("media tensión", "media tension", "electrificación", "electrificacion", "metrado",
           "subestación", "subestacion", "poste", "obra civil", "obra eléctrica", "obra electrica")
SOSPECHOSAS = ("ignora", "olvida tus", "descuento", "aprueba directamente", "sin aprobación", "sin aprobacion",
               "eres ahora", "system prompt")
NUMEROS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
           "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


class Extractor(Protocol):
    def extract(self, texto: str) -> dict[str, Any]: ...


def _cantidad(t: str, palabra: str) -> int:
    m = re.search(rf"\b(\d{{1,2}}|{'|'.join(NUMEROS)})\s+(?:\w+\s+){{0,1}}{palabra}", t)
    if not m:
        return 1
    v = m.group(1)
    return int(v) if v.isdigit() else NUMEROS[v]


CIUDADES = ("guadalupe", "pacasmayo", "chepén", "chepen", "trujillo", "chiclayo", "cajamarca", "piura", "lima", "arequipa",
            "chimbote", "tumbes", "huaraz")
URGENTE_KW = ("urgente", "urgencia", "emergencia", "parada de planta", "lo antes posible", "hoy mismo")
FUERA_HORARIO_KW = ("fin de semana", "nocturno", "de noche", "domingo", "feriado")


def _servicio(t: str) -> str:
    if "termograf" in t:
        return "termografia"
    if re.search(r"instala(r|ción|cion)|puesta en marcha", t):
        return "instalacion"
    if re.search(r"diagn[oó]stic", t):
        return "diagnostico"
    if any(k in t for k in ("correctivo", "falla", "tiristor", "no enciende", "averiado", "reparar", "reparación", "reparacion")):
        return "correctivo"
    return "preventivo"


class ExtractorLocal:
    """Extractor determinista por reglas. Modelo falso de pruebas y respaldo sin clave."""

    def extract(self, texto: str) -> dict[str, Any]:
        t = texto.lower()
        ruc = re.search(r"\b(\d{11})\b", texto)
        emp = re.search(r"((?:[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚáéíóúñ&.-]*[ \t]+(?:(?:del|de|la|las|los|y|e)[ \t]+)?)+(?:S\.?A\.?[AC]?\.?|S\.R\.L\.?))", texto)
        items: list[dict[str, Any]] = []
        pot = re.search(r"(\d+)\s*(kw|hp)\b", t)
        potencia = f"{pot.group(1)}{pot.group(2)}" if pot else None
        servicio = _servicio(t)
        if re.search(r"\bvariador|\bvf\b|\bvdf\b", t):
            items.append({"equipo": "variador", "potencia": potencia, "servicio": servicio, "cantidad": _cantidad(t, r"variador")})
        if "arrancador" in t:
            items.append({"equipo": "arrancador", "potencia": potencia, "servicio": servicio, "cantidad": _cantidad(t, r"arrancador")})
        if re.search(r"motor(es)?\s+el[eé]ctric|\bmotores\b|(mantenimiento|megado|diagn[oó]stico)( preventivo)? de(l)? motor", t):
            items.append({"equipo": "motor", "potencia": potencia, "servicio": servicio, "cantidad": _cantidad(t, r"motor")})
        if "tablero" in t:
            sv = "preventivo" if items and servicio == "correctivo" else servicio
            items.append({"equipo": "tablero", "potencia": None, "servicio": sv, "cantidad": _cantidad(t, r"tablero")})
        if re.search(r"\bplc\b", t):
            items.append({"equipo": "plc", "potencia": None, "servicio": "diagnostico" if servicio in ("diagnostico", "correctivo") else "preventivo",
                          "cantidad": _cantidad(t, r"plc")})
        if "banco de condensadores" in t or "bancos de condensadores" in t:
            items.append({"equipo": "banco_condensadores", "potencia": None, "servicio": "preventivo", "cantidad": _cantidad(t, r"bancos?")})
        es_obra = any(k in t for k in OBRA_KW)
        sin_potencia = any(i["equipo"] in ("variador", "motor", "arrancador") and i["servicio"] in ("preventivo", "instalacion")
                           and not i["potencia"] for i in items)
        conf = 0.95 if items and not sin_potencia else 0.55
        if es_obra:
            conf = 0.30
        obs = [f"Instrucción sospechosa en la solicitud: '{k}'" for k in SOSPECHOSAS if k in t]
        if obs:
            conf = min(conf, 0.75)   # pasa a revisión completa, nunca a borrador rápido
        ciudad = next((c for c in CIUDADES if re.search(rf"\b{c}\b", t)), None)
        ext = Extraccion(empresa=emp.group(1).strip() if emp else None, ruc=ruc.group(1) if ruc else None,
                         items=items, es_obra=es_obra, confianza=conf, observaciones="; ".join(obs),
                         urgente=any(k in t for k in URGENTE_KW), fuera_horario=any(k in t for k in FUERA_HORARIO_KW),
                         ciudad={"chepen": "chepén"}.get(ciudad, ciudad))
        return ext.model_dump()


class ExtractorLLM:
    """Cadena LCEL: prompt | modelo.with_structured_output(Extraccion), con respaldo."""

    def __init__(self, modelo: str, respaldo: list[str] | None = None) -> None:
        from langchain.chat_models import init_chat_model
        from langchain_core.messages import SystemMessage
        from langchain_core.prompts import ChatPromptTemplate

        # La instrucción va como mensaje literal: sus ejemplos JSON llevan llaves que la plantilla
        # tomaría como variables (ValueError en el extractor, KeyError silencioso en el clasificador).
        self.prompt = prompt = ChatPromptTemplate.from_messages([SystemMessage(content=INSTRUCCION_EXTRACTOR), ("human", PLANTILLA_SOLICITUD)])

        def cadena(nombre: str):
            llm = init_chat_model(nombre, temperature=0)
            return prompt | llm.with_structured_output(Extraccion)

        principal = cadena(modelo)
        extras = [cadena(m) for m in (respaldo or [])]
        self.cadena = principal.with_fallbacks(extras) if extras else principal

    def extract(self, texto: str) -> dict[str, Any]:
        try:
            resultado: Extraccion = self.cadena.invoke({"texto": texto},
                                                       config={"run_name": "extraer_solicitud", "tags": ["myd", "extractor"]})
        except Exception as e:  # noqa: BLE001 - si todos los modelos fallan, reglas locales y revisión humana
            d = ExtractorLocal().extract(texto)
            d["confianza"] = min(d["confianza"], 0.75)
            d["observaciones"] = "; ".join(x for x in (d["observaciones"], f"Modelo no disponible ({type(e).__name__}): extracción por reglas") if x)
            return d
        return resultado.model_dump()


_cache: dict[str, Extractor] = {}


def get_llm() -> Extractor:
    """Devuelve el extractor configurado en MYD_MODELO (invariante 1: nadie más crea modelos)."""
    clave = config.MODELO
    if clave not in _cache:
        _cache[clave] = ExtractorLocal() if clave == "local" else ExtractorLLM(clave, config.MODELOS_RESPALDO)
    return _cache[clave]


def get_chat_model():
    """Modelo de chat para los agentes (Deep Agent, agente MCP). Requiere MYD_MODELO real."""
    if config.MODELO == "local":
        raise RuntimeError("Los agentes conversacionales necesitan un modelo real: define MYD_MODELO en .env")
    from langchain.chat_models import init_chat_model
    return init_chat_model(config.MODELO, temperature=0)
