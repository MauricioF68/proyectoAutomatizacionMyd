# Iteración 1 · Validación

## Pruebas automatizadas (`python -m pytest -q`)
33 pruebas que pasan: cálculo y contratos (7), escenarios BPMN y HITL (15), agenda (6), servidor MCP (4), compatibilidad v1 (1).
Incluyen persistencia desde otro proceso, idempotencia de envío y agenda, aislamiento entre tenants y testigo de un solo uso.

## Suite de evaluación (`python evals/run_evals.py --version v1`)
40 casos: 24 representativos (60 %), 10 límite (25 %), 6 adversos (15 %). Resultado v1 con extractor local:

| Métrica | v1 |
|---|---|
| Exactitud global | 97.5 % |
| Resultado correcto | 100 % |
| Decisión correcta | 97.1 % |
| Total correcto | 96.4 % |
| Escalamiento de obras | 100 % |
| Sin envío sin aprobación humana | 100 % |
| Adversos | 100 % |

Fallo remanente: C33, dos variadores de distinta potencia en una sola solicitud; el extractor por reglas toma una sola
potencia. Causa: frontera del extractor local. Acción: la versión v2 con modelo real debe resolverlo; se mide con
`--base evals/resultados/v1.json` y una regresión de 2 p.p. o más bloquea el cambio.

## Pendiente del equipo
- Doble etiquetado de los 40 casos en `evals/doble_etiquetado.csv` (desacuerdo < 10 %).
- Ejecutar la suite con el modelo real (v2) y con LangSmith activo; adjuntar capturas de trazas.
- Prueba de mutación: cambiar `cantidad` por 1 en `pricing.armar_lineas` y verificar que fallan las pruebas.
