# Iteración 1 · Plan de trabajo

| Decisión | Elección | Motivo |
|---|---|---|
| Orquestación | LangGraph 1.2 (`StateGraph`) | Ramas, ciclo de ajustes y pausas HITL (S9) |
| Modelo | `init_chat_model` configurable + `with_fallbacks` | Cambiar de proveedor sin tocar el grafo; tolerar 429/503 |
| Salida del modelo | `with_structured_output(Extraccion)` | Contrato validado, sin parsear texto |
| Persistencia | `SqliteSaver` (prototipo) → AgentCore Memory / Postgres (producción) | La aprobación puede tardar días (S10) |
| Registro | SQLite con transacciones y `tenant_id` | Correlativo sin repetidos, auditoría, aislamiento |
| Interfaz | Streamlit | Demo y operación por el administrador |
| Herramientas para agentes | Servidor MCP (FastMCP) | Reutilizable por cualquier agente (S5) |

## Orden de construcción
1. Contratos y cálculo con pruebas. 2. Extractor (local y LCEL). 3. Grafo P01+P02 con HITL. 4. P03 con HITL.
5. Registro SQLite y eventos. 6. Servidor MCP. 7. Panel. 8. Suite de evaluación.

## Correcciones del equipo al plan propuesto por el asistente
| Paso propuesto | Problema | Corrección |
|---|---|---|
| Aprobar desde el panel modificando el JSON | HITL fuera del grafo, sin reanudación | `interrupt_before` + checkpointer |
| `MemorySaver` | Se pierde al reiniciar | `SqliteSaver` y prueba de reanudación en otro proceso |
| Cantidad fija en 1 | Totales incorrectos con varias unidades | Campo `cantidad` en el contrato |

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| | Asistente de código | | |
