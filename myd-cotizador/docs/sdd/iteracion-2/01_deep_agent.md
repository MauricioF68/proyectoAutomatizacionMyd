# Iteración 2 · Deep Agent

## Por qué escalar a Deep Agent (S11)
Un correo real de MYD puede mezclar varias tareas: pedir una cotización nueva, aceptar otra y preguntar por una tercera.
Eso cumple las tres señales: más de 5 pasos, experticias distintas (comercial y operativa) y artefactos que recordar
entre pasos (borradores, números de cotización).

## Diseño (`src/myd/agentes/deep_agent.py`)
| Pilar | Implementación |
|---|---|
| Planificación | `write_todos` de deepagents: el plan vive en el estado |
| Subagentes | `agente-comercial` (buscar_paquete, solicitar_cotizacion, consultar_cotizacion) y `agente-operativo` (registrar_aceptacion, consultar_cotizacion), cada uno con contexto limpio |
| Memoria | Sistema de archivos virtual de deepagents (`files` en el estado) para borradores y notas |
| Instrucción | `INSTRUCCION_SUPERVISOR` en 6 bloques con delimitación (`prompts.py`) |

| Límite operativo | Valor | Dónde |
|---|---|---|
| `recursion_limit` | 30 pasos | `LIMITE_PASOS` |
| Presupuesto de tokens | 40 000 por ejecución | `PresupuestoTokens` (callback que corta) |
| Profundidad de delegación | 1 nivel | Los subagentes no reciben la herramienta `task` |
| Política de terminación | Devuelve `escalar=True` con el motivo | `ejecutar()` |

deepagents agrega además un subagente `general-purpose` que hereda solo las herramientas del supervisor
(`consultar_cotizacion`, de solo lectura), así que no amplía permisos.

HITL: `interrupt_on={"registrar_aceptacion": True}`. Ninguna herramienta del Deep Agent envía ni agenda: eso sigue
pasando por la bandeja de aprobación o por el MCP en dos pasos.

## Comparación con el grafo de la iteración 1
| | Grafo (iteración 1) | Deep Agent (iteración 2) |
|---|---|---|
| Quién decide la ruta | El código (aristas) | El supervisor, en ejecución |
| Cuándo conviene | Una solicitud por mensaje | Mensajes con varias intenciones |
| Riesgo | Rigidez | Divergencia y costo → 4 límites |

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| | Asistente de código | | |
