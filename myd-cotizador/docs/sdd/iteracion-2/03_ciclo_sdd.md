# Iteración 2 · Constitución, especificación, plan y tareas

## Cambios a la constitución
Se agregan las invariantes 9 a 13 de [CLAUDE.md](../../../CLAUDE.md): idempotencia y dos pasos, texto del cliente como
dato, aislamiento por tenant en la infraestructura, credenciales fuera del código y regla de explicabilidad.

## Especificación
- Supervisor `supervisor-myd` con dos subagentes y los 4 límites (ver [01_deep_agent.md](01_deep_agent.md)).
- Multi-tenencia por `tenant_id` (ver [02_tenant.md](02_tenant.md)).
- Despliegue en AgentCore con entrada por API Gateway + Cognito ([ARQUITECTURA.md](../../ARQUITECTURA.md)).

## Plan
1. Herramientas `@tool` sobre `servicio.py`. 2. Deep Agent con límites. 3. `tenant_id` en registro, hilos y archivos.
4. Entrypoint AgentCore y Dockerfile. 5. Diagramas. 6. Costos. 7. Video.

## Tareas
| # | Tarea | Responsable | Estado |
|---|---|---|---|
| T11 | Deep Agent con 2 subagentes y límites | Arquitecto | Hecho (`agentes/deep_agent.py`) |
| T12 | Multi-tenencia en registro y grafo | Calidad y gobernanza | Hecho |
| T13 | Entrypoint AgentCore + Dockerfile | Arquitecto | Hecho (`deploy/agentcore/`) |
| T14 | Desplegar en AWS y capturar CloudWatch | Rotativo | Pendiente (requiere cuenta AWS) |
| T15 | Medir línea base y actualizar costos | Analista de proceso | Pendiente |
| T16 | Grabar video | Todo el equipo | Pendiente |

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| | Asistente de código | | |
