# 04 · Tareas

| Fase | Tarea | Archivos | Estado |
| --- | --- | --- | --- |
| F1 | Esquema y semilla de la base de datos de cotización | `src/myd/catalogo.py`, `data/semilla/catalogo_myd.json`, `scripts/sembrar_bd.py` | Hecho |
| F1 | Motor de precios con rangos, recargos, descuentos, traslado y margen | `src/myd/pricing.py`, `src/myd/decision.py` | Hecho |
| F2 | Clasificador de correos (modelo + reglas + política de umbral) | `src/myd/clasificador.py`, `decision/umbrales.py`, `bpmn/P00_bandeja.bpmn` | Hecho |
| F2 | Extractor con respaldo a reglas si el modelo falla | `src/myd/llm.py`, `src/myd/prompts.py` | Hecho |
| F3 | Gmail: lectura, etiquetas, envío en el hilo con PDF | `src/myd/integraciones/correo.py`, `src/myd/entrega.py` | Hecho (probado con servicio falso) |
| F3 | Aviso inmediato con Pub/Sub y revisión de respaldo | `src/myd/integraciones/avisos_gmail.py`, `scripts/escuchar_gmail.py` | Hecho (falta probar con la cuenta real) |
| F3 | Bandeja P00 y cola de respuestas con aprobación | `src/myd/bandeja.py`, `src/myd/respuestas.py` | Hecho |
| F4 | Google Calendar, técnico asignado, confirmación al cliente | `src/myd/integraciones/calendario.py`, `src/myd/graph.py` | Hecho (falta probar con la cuenta real) |
| F6 | API FastAPI con login y roles | `src/myd/api/` | Hecho |
| F6 | Interfaz React y reportería con Excel | `web/`, `src/myd/api/reportes.py` | Hecho |
| F5 | Suite v2 (49 casos + 25 correos) y documentación | `evals/`, `docs/sdd/iteracion-3/` | Hecho |
| F5 | Prueba real: 12 correos, uno por trayectoria | — | Pendiente del equipo (necesita credenciales) |
| F7 | Corrige plantillas del modelo: las llaves de los ejemplos JSON rompían el extractor y anulaban el clasificador con Gemini | `src/myd/llm.py`, `src/myd/clasificador.py`, `tests/test_prompts_llm.py` | Hecho (01/12/2026) |
| F7 | Ids únicos del correo simulado (en Windows se pisaban) | `src/myd/integraciones/correo.py` | Hecho (30/11/2026) |
| F7 | Bandeja de solicitudes: casos con estado de negocio, pestañas y contadores, rebotes asociados al envío | `src/myd/casos.py`, `src/myd/servicio.py`, `src/myd/bandeja.py`, `src/myd/api/main.py` (`/api/bandeja`) | Hecho (01/12/2026) |
| F7 | Completar o corregir datos y volver a cotizar por el flujo normal; marcar caso atendido; motivo obligatorio al cambiar precio | `src/myd/servicio.py`, `src/myd/api/main.py`, `tests/test_bandeja_casos.py` | Hecho (01/12/2026) |
| F7 | Interfaz: página Solicitudes (tabla + 👁 Ver) y modal del caso; Aprobación pasa a Histórico con buscador | `web/src/pages/Bandeja.tsx`, `web/src/components/CasoModal.tsx`, `web/src/pages/Aprobacion.tsx`, `web/src/components/Layout.tsx`, `web/src/main.tsx` | Hecho (01/12/2026) · reemplaza `Correos.tsx` |
