"""Trazas por nodo (S10). Cada nodo deja su latencia en el estado y en la tabla de eventos.

Si LANGSMITH_TRACING=true, LangChain/LangGraph envían además la traza completa a LangSmith.
"""
from __future__ import annotations

import functools
import time
from typing import Any, Callable


def trazado(nombre: str) -> Callable:
    def deco(fn: Callable[[dict], dict]) -> Callable[[dict], dict]:
        @functools.wraps(fn)
        def envuelto(estado: dict) -> dict:
            t0 = time.perf_counter()
            error = None
            try:
                parche = fn(estado) or {}
            except Exception as e:  # se registra el fallo y se relanza: los fallos también se trazan
                error = f"{type(e).__name__}: {e}"
                raise
            finally:
                ms = round((time.perf_counter() - t0) * 1000, 2)
                traza = {"nodo": nombre, "ms": ms, "error": error}
            return {**parche, "trazas": [traza]}
        return envuelto
    return deco


def config_ejecucion(thread_id: str, tenant_id: str, flujo: str, recursion_limit: int) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit,
            "run_name": f"MYD-{flujo}", "tags": ["MYD", flujo, tenant_id], "metadata": {"tenant_id": tenant_id}}
