# MyD Controles Industriales · Cotizador agéntico

Automatiza la cotización de **mantenimiento por paquetes** (variadores, tableros, correctivos). Obras y media tensión se **escalan**, no se calculan.

## Invariantes (se leen en cada sesión)
1. Solo `get_llm()` (src/myd/llm.py) instancia modelos.
2. **Toda aritmética va en código** (`pricing.py`, Decimal). El LLM nunca calcula precios.
3. **Una probabilidad nunca otorga autorización**: la política (`decision.py`) manda; todo envío requiere aprobación humana.
4. Obra/metrado/equipo fuera de catálogo → `ESCALAR`, sin calcular.
5. Precio de venta ≠ precio de lista → alerta y revisión humana.
6. Plantilla única de PDF: USD, IGV 18%, validez y pago de `data/condiciones.json`, numeración `DT-26-###`.
7. Datos ficticios en pruebas y video: nunca RUC, clientes ni montos reales; no subir Excel originales.
8. Cada decisión se registra en `salida/registro.json` (trazabilidad).

## Estructura
`bpmn/` contrato de procesos · `src/myd/` grafo LangGraph · `decision/umbrales.py` (protegido) · `data/` catálogo y pruebas · `tests/` · `app.py` panel.

## Comandos
`make test` · `make demo` · `make bpmn`
