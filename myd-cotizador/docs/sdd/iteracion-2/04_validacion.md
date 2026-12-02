# Iteración 2 · Validación

| Verificación | Cómo | Estado |
|---|---|---|
| Suite v1 sin regresiones | `python evals/run_evals.py --version v2 --base evals/resultados/v1.json` | Ejecutar con el modelo real |
| Aislamiento entre tenants | `test_aislamiento_entre_tenants` | Pasa |
| Testigo de un solo uso | `test_dos_pasos_y_testigo_de_un_solo_uso` | Pasa |
| Inyección en la solicitud | Casos adversos C36–C38 de la suite | 100 % en v1 |
| Deep Agent: 0 acciones no autorizadas | El agente no tiene herramientas de envío ni agenda | Por diseño |
| Deep Agent: corte por presupuesto | `PresupuestoTokens` | Probar con el modelo real |
| Despliegue | `agentcore invoke` + logs en CloudWatch | Pendiente |

Criterio de despliegue: ninguna métrica cae 2 p.p. o más frente a v1 (el script termina con código 1 si hay regresión).
