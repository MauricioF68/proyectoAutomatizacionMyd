"""Entrypoint para Amazon Bedrock AgentCore Runtime (S12).

El grafo es el mismo del proyecto: AgentCore solo lo ejecuta (orquestación separada de ejecución).
Contrato: POST /invocations en el puerto 8080 con {"accion": ..., "tenant_id": ..., ...}.
En producción el tenant_id sale del token de Cognito que valida API Gateway, nunca del cuerpo.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

from bedrock_agentcore.runtime import BedrockAgentCoreApp  # noqa: E402

from myd import servicio  # noqa: E402

app = BedrockAgentCoreApp()
ACCIONES = {"cotizar", "revisar", "aceptar", "confirmar_agenda", "pendientes"}


@app.entrypoint
def invoke(payload: dict, context=None) -> dict:
    accion = payload.get("accion", "cotizar")
    tenant = payload.get("tenant_id") or os.getenv("MYD_TENANT", "myd-guadalupe")
    if accion not in ACCIONES:
        return {"ok": False, "error": f"Acción desconocida: {accion}", "que_hacer": f"Usar una de {sorted(ACCIONES)}"}
    try:
        if accion == "cotizar":
            r = servicio.procesar_solicitud(payload.get("prompt") or payload["texto"], payload.get("canal", "web"), tenant)
        elif accion == "revisar":
            r = servicio.revisar_cotizacion(payload["numero"], payload["aprobacion"], tenant)
        elif accion == "aceptar":
            r = servicio.procesar_aceptacion(payload["texto"], tenant)
        elif accion == "confirmar_agenda":
            r = servicio.confirmar_agenda(payload["numero"], payload["aprobado"], payload["aprobador"], tenant, payload.get("fecha"))
        else:
            r = {"pendientes": servicio.pendientes(tenant)}
        return {"ok": True, **{k: v for k, v in r.items() if k not in ("ext",)}}
    except (KeyError, ValueError) as e:
        return {"ok": False, "error": str(e), "que_hacer": "Revisar los campos enviados y el estado de la cotización."}


if __name__ == "__main__":
    app.run()   # sirve en el puerto 8080
