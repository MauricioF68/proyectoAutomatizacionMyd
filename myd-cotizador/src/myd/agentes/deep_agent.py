"""Deep Agent de MYD (S11, iteración 2): supervisor que planifica y delega en dos subagentes.

Cuatro pilares:  plan (write_todos) · subagentes con contexto limpio · memoria de archivos
virtual (borradores en el estado) · instrucción de 6 bloques.
Cuatro límites operativos (en código, no en el prompt):
  1. recursion_limit           -> LIMITE_PASOS
  2. presupuesto de tokens     -> PresupuestoTokens (corta la ejecución)
  3. profundidad de delegación -> los subagentes no reciben la herramienta task
  4. política de terminación   -> si se corta, devuelve el último mensaje útil y escala

Uso:  python -m myd.agentes.deep_agent "texto del correo"   (requiere MYD_MODELO real)
"""
from __future__ import annotations

import sys
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from ..llm import get_chat_model
from ..prompts import INSTRUCCION_COMERCIAL, INSTRUCCION_OPERATIVO, INSTRUCCION_SUPERVISOR
from .herramientas import buscar_paquete, consultar_cotizacion, delimitar, registrar_aceptacion, solicitar_cotizacion

LIMITE_PASOS = 30
LIMITE_TOKENS = 40_000


class PresupuestoAgotado(RuntimeError):
    pass


class PresupuestoTokens(BaseCallbackHandler):
    """Suma los tokens de cada llamada al modelo y corta la ejecución al superar el presupuesto."""

    def __init__(self, limite: int) -> None:
        self.limite, self.usados = limite, 0

    def on_llm_end(self, response, **kwargs: Any) -> None:
        for gen in response.generations:
            for g in gen:
                uso = getattr(getattr(g, "message", None), "usage_metadata", None) or {}
                self.usados += int(uso.get("total_tokens", 0))
        if self.usados > self.limite:
            raise PresupuestoAgotado(f"Presupuesto de {self.limite} tokens agotado ({self.usados})")


SUBAGENTE_COMERCIAL = {
    "name": "agente-comercial",
    "description": "Prepara borradores de cotización de mantenimiento a partir del correo del cliente.",
    "system_prompt": INSTRUCCION_COMERCIAL,
    "tools": [buscar_paquete, solicitar_cotizacion, consultar_cotizacion],
}
SUBAGENTE_OPERATIVO = {
    "name": "agente-operativo",
    "description": "Registra la aceptación del cliente y propone la fecha de la visita técnica.",
    "system_prompt": INSTRUCCION_OPERATIVO,
    "tools": [registrar_aceptacion, consultar_cotizacion],
}


def construir(model=None, checkpointer=None):
    from deepagents import create_deep_agent
    return create_deep_agent(
        model=model or get_chat_model(),
        tools=[consultar_cotizacion],
        system_prompt=INSTRUCCION_SUPERVISOR,
        subagents=[SUBAGENTE_COMERCIAL, SUBAGENTE_OPERATIVO],
        interrupt_on={"registrar_aceptacion": True},   # HITL: una persona revisa antes de registrar
        checkpointer=checkpointer,
        name="supervisor-myd",
    )


def ejecutar(correo: str, agente=None, thread_id: str = "deep-001") -> dict:
    agente = agente or construir()
    presupuesto = PresupuestoTokens(LIMITE_TOKENS)
    cfg = {"configurable": {"thread_id": thread_id}, "recursion_limit": LIMITE_PASOS, "callbacks": [presupuesto],
           "run_name": "MYD-deep-agent", "tags": ["MYD", "deep-agent"]}
    try:
        r = agente.invoke({"messages": [("user", delimitar(correo))]}, cfg)
        return {"ok": True, "respuesta": r["messages"][-1].content, "tokens": presupuesto.usados,
                "archivos": list(r.get("files", {}) or {})}
    except PresupuestoAgotado as e:
        return {"ok": False, "escalar": True, "motivo": str(e), "tokens": presupuesto.usados}
    except Exception as e:  # GraphRecursionError u otros: política de terminación
        return {"ok": False, "escalar": True, "motivo": f"{type(e).__name__}: {e}", "tokens": presupuesto.usados}


if __name__ == "__main__":
    print(ejecutar(" ".join(sys.argv[1:]) or "Soy Cliente Agro S.A.C. RUC 20000000001, necesito mantenimiento de un variador de 45 kW."))
