---
name: agente-nuevo
description: Crear o modificar un nodo/agente del grafo. Obliga a leer el .bpmn correspondiente antes de escribir código.
---
1. Leer `bpmn/P0X_*.bpmn` del proceso afectado. El diagrama es el contrato.
2. Verificar que el nodo existe en el BPMN; si no, proponer primero el cambio del diagrama.
3. Implementar en `src/myd/graph.py`; modelos solo vía `get_llm()`; aritmética solo en `pricing.py`.
4. Añadir un test en `tests/` por cada escenario del BPMN (feliz, incompleto, duplicado, obra, aceptación).
5. Ejecutar `make test`.
