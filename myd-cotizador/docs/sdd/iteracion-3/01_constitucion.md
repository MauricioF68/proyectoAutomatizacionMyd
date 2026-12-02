# 01 · Constitución (cambios de la iteración 3)

Se mantienen las invariantes 1 a 13 de `CLAUDE.md` y se agregan cuatro, cada una con el error que evita:

| # | Invariante | Error que evita |
| --- | --- | --- |
| 14 | Nada sale al cliente sin aprobación humana. La cotización sale al aprobarla; las demás respuestas (pedir datos, duplicado, rechazo) esperan en la cola `respuestas`. | Correos automáticos equivocados a clientes reales. |
| 15 | Cada correo se procesa una sola vez y nunca se borra ni va a Spam; lo dudoso va a revisión humana. | Cotizaciones duplicadas o solicitudes perdidas. |
| 16 | Los precios viven en la base de datos y solo cambian por un administrador, con motivo e historial. El modelo lee, nunca escribe. | Precios alterados sin rastro. |
| 17 | Las credenciales de Google solo en `secretos/` (fuera de git) o en Secrets Manager. | Filtración del acceso al correo de la empresa. |

**Decisión de diseño:** el backend se queda en Python (LangGraph, LangChain, MCP, deepagents no existen para PHP). La interfaz web es React y habla con una API FastAPI que solo expone `servicio.py`.

## Registro de revisión

| Fecha | Revisor | Decisión | Comentario |
| --- | --- | --- | --- |
| | | | |
