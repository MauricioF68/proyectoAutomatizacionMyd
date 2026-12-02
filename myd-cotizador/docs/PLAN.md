# Plan del proyecto · Automatización de cotizaciones de MyD Controles Industriales (Guadalupe, La Libertad)

## 1. El problema (línea base acordada)
- ~60 cotizaciones al mes, elaboradas a mano en Excel y convertidas a PDF.
- Hallazgos sobre cotizaciones reales: moneda y validez inconsistentes (10 vs 15 días), formas de pago distintas, numeración mixta ("DT 26-004" / "DT-26-197"), paginación errónea ("Pág. 03 de 02"), celdas #REF! en Excel, precio de venta distinto del de lista sin explicación.
- Métricas a medir (completar con datos propios de MyD): minutos por cotización hoy ___ ; objetivo con agentes ___ ; errores de formato por mes ___ ; cotizaciones sin seguimiento ___.
- Nada de este trabajo deja un rastro estructurado.

## 2. Alcance
DENTRO: mantenimiento por paquetes (variador 45 kW, variador 150 HP, correctivo por tiristor, tablero eléctrico).
FUERA (se escala al administrador, sin calcular): electrificación de pozos, media tensión y cualquier metrado.

## 3. Procesos To-Be (BPMN 2.0, carpeta bpmn/)
| Proceso | Disparador | Desenlaces | HITL |
|---|---|---|---|
| P01 Recepción de solicitud | correo o WhatsApp | pide datos · escala obra · pasa a P02 | revisión de obra |
| P02 Cotización | solicitud válida | cotización enviada · borrador devuelto | aprobación del administrador |
| P03 Aceptación y agenda | respuesta del cliente | mantenimiento agendado · caso escalado | revisión si no liga con cotización |

## 4. Arquitectura v1
Canal (correo/WhatsApp) → Orquestador LangGraph → Ingesta y extracción → Cotización (catálogo + cálculo en código) → Documento (PDF plantilla única) → Aceptación y agenda.
Capas: cognitiva (`get_llm()`), conocimiento (catálogo y condiciones), herramientas (PDF, .ics, registro), gobierno (trazas en registro.json, cola de aprobación).

## 5. Arquitectura v2 (capa de decisión)
`decidir()` devuelve una opción y una confianza; la política determinista (`decision/umbrales.py`) manda:
- p ≥ 0.90 → borrador listo (igual requiere aprobación humana)
- 0.60 ≤ p < 0.90, o total > USD 2,500, o alerta de precio → revisión completa
- p < 0.60, obra o fuera de catálogo → escalar
Bucle de calibración (siguiente fase): cada decisión humana es una etiqueta para recalibrar umbrales.

## 6. Entorno agéntico
CLAUDE.md con 8 invariantes · skill `/agente-nuevo` (lee el .bpmn antes de codificar) · hooks `proteger.sh` y `verificar_python.sh` · puertas de calidad: (1) aritmética determinista, (2) escalamiento de obra, (3) no duplicar ni aprobar dos veces, (4) datos ficticios.

## 7. Guion del video (≈ 8 min)
1. Problema y números (1 min). 2. BPMN P01-P03 (2 min). 3. Arquitectura v1 y v2 (1.5 min). 4. Entorno CLAUDE.md, skill, hooks (1 min). 5. Demo: caso feliz → aprobación → PDF → aceptación → .ics; luego datos incompletos, duplicado y obra (2 min). 6. Resultados y siguientes pasos (0.5 min).
Antes de grabar: usar solo datos ficticios.

## 8. Supuestos (corregir si alguno no aplica)
Modelo local determinista por defecto (`MYD_LLM=local`); la integración con Claude se enchufa en `get_llm()`. Aceptación llega por el mismo hilo con número de cotización. Moneda USD. El correlativo ficticio arranca en DT-26-198.

## 9. Versión 2 (30-11-2026)
Se incorporaron los lineamientos de las sesiones 5 a 13: modelo real con LangChain y salida estructurada, cantidad en el
cálculo, HITL dentro del grafo con checkpointer SQLite, P03 con confirmación de agenda, registro SQLite con tenant,
eventos y testigos, servidor MCP en dos pasos, Deep Agent con límites, suite de 40 casos 60/25/15, despliegue en
AgentCore, calculadora de ROI/TCO y artefactos SDD (`docs/sdd/`). Detalle en README.md y docs/ARQUITECTURA.md.
