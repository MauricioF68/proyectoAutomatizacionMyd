# 05 · Validación

## Automática (sin red: Gmail y Calendar simulados, modelo local)

| Criterio | Meta | Resultado | Fuente |
| --- | --- | --- | --- |
| Tests | Todos pasan | 78 de 78 | `python -m pytest -q` |
| Exactitud global de la suite v2 (49 casos: 29 / 13 / 7) | ≥ 95 % | 98.0 % | `evals/resultados/v2.json` |
| Sin envío autónomo | 100 % | 100 % | suite v2 |
| Escalamiento correcto | 100 % | 100 % | suite v2 |
| Clasificador de correos (25 correos) | ≥ 85 % | 92.0 % | `evals/correos.jsonl` |
| Solicitudes perdidas por el clasificador | 0 | 0 (100 % sin pérdidas) | suite v2 |
| Comparación con v1 (umbral 2 p.p.) | Sin regresiones | Sin regresiones; límite +2.3 p.p. | `run_evals.py --base` |

Caso que falla y se explica: **C32** (dos potencias distintas en un mismo correo); el extractor local toma solo una. Se espera que lo resuelva el modelo real.
Correos que fallan: **M20** (correo personal sin señales → dudoso en vez de no relacionado: error en el lado seguro) y **M23** (proveedor que ofrece variadores → solicitud: falso positivo barato).

Los montos esperados de la suite se calcularon a mano a partir de la fórmula de la especificación (por ejemplo C14: 2 × 1600 + 3 × 250 = 3950; 5 equipos → −5 % = −197.50; 3752.50 + IGV 675.45 = 4427.95).

## Pendiente: prueba real

Con la cuenta de Gmail de prueba, enviar 12 correos desde otra cuenta, uno por trayectoria, y registrar aquí resultado, tiempo y captura. Repetir la suite con `MYD_MODELO` real:
`python evals/run_evals.py --version v3-modelo-real --base evals/resultados/v2.json`

## Bandeja de solicitudes (01/12/2026)

Diseño aprobado por Mauricio: [07_propuesta_bandeja.md](07_propuesta_bandeja.md), variante 2.1-B (tabla + botón «Ver» + modal).
Decisiones: Aprobación queda como histórico/buscador; «Completar datos y cotizar» entra en esta entrega; por defecto solo lo
pendiente («Ver todo» muestra el resto); la confianza del modelo solo la ve el rol administrador.

| Verificación | Resultado |
| --- | --- |
| `pytest -q` | 85 pasan (5 nuevas en `test_bandeja_casos.py`, 2 en `test_prompts_llm.py`) |
| `ruff check src tests evals scripts app.py` | Sin errores |
| `run_evals.py --version bandeja-v3 --base v2` (modelo local) | 98.0 % → 98.0 %, sin regresiones |
| `npm run build` | Sin errores (aviso de tamaño del paquete JS > 500 kB) |
| Prueba en navegador con la base real | Pestañas y contadores correctos; modal: mensaje, cotización, trazabilidad, editar precio, rechazar, completar datos; rebotes de técnicos asociados a su agenda |
| Envíos durante la prueba | Ninguno (no se confirmó ningún envío) |

Pendiente: los correos procesados antes de este cambio no guardaban el hilo del grafo, así que en «Falta información»
no muestran «Lo que entendió el sistema»; los nuevos sí.

## Registro de revisión

| Fecha | Revisor | Decisión | Comentario |
| --- | --- | --- | --- |
| | | | |
