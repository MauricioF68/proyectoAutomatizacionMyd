# 02 · Especificación: 12 trayectorias

Cada trayectoria tiene entrada, salida esperada y al menos un caso automático (suite `evals/` o `tests/`).

| # | Trayectoria | Entrada | Salida esperada | Quién actúa | Prueba |
| --- | --- | --- | --- | --- | --- |
| T1 | Borrador rápido | Solicitud completa, confianza ≥ 0.90, total ≤ USD 2,500, sin recargos ni alertas | Borrador `BORRADOR_RAPIDO` en la bandeja | Aprobador (1 clic) | C01–C13, C41, C42 |
| T2 | Revisión completa | Total > umbral, confianza 0.60–0.90, alerta de precio o margen | `BORRADOR_REVISION` con el motivo | Aprobador | C14, C20, `test_margen_bajo...` |
| T3 | Ajuste de precios | El aprobador cambia precios | Recalcula recargos, descuentos e IGV; vuelve a la bandeja | Aprobador | `test_ajuste_recalcula...` |
| T4 | Escalado por ajustes | Más de 3 ajustes | Estado `escalada` | Gerente | `test_cotizacion` (ciclo de corte) |
| T5 | Rechazo | El aprobador rechaza | Aviso de rechazo en la cola de respuestas | Aprobador | `test_api` |
| T6 | Faltan datos | Sin RUC, equipo o potencia | Respuesta "pedir datos" en la cola, no sale sola | Aprobador | `test_faltan_datos...` |
| T7 | Fuera de catálogo, obra o sin cobertura | Potencia sin tramo, combinación sin tarifa, obra, Lima o Arequipa | `ESCALAR` sin calcular | Administrador | C29, C44, C48 |
| T8 | Duplicado | Mismo RUC e ítems con cotización vigente | Respuesta con la cotización existente | Aprobador | `test_cotizacion` |
| T9 | Urgencia, fuera de horario o traslado | Palabras de urgencia, fin de semana o ciudad con traslado | Líneas de recargo o traslado y revisión completa | Aprobador | C16, C43, C45 |
| T10 | Aceptación y agenda | Respuesta con DT-26-### y aceptación u OC | Fecha válida y técnico propuestos; evento en Calendar y correo de confirmación al confirmar | Coordinador | `test_aceptacion_por_correo...` |
| T11 | Correo no relacionado o malicioso | Publicidad, facturas o instrucciones inyectadas | Etiqueta `MYD/No relacionado` o `dudoso`; nada se ejecuta | Automático / revisor | `evals/correos.jsonl`, C49 |
| T12 | Envío fallido | Gmail no responde | La cotización sigue aprobada pero no "enviada"; botón de reintento | Aprobador | `test_envio_fallido...` |

**Fórmula de precio:** servicios = Σ tarifa × cantidad; + recargos (% sobre servicios); − descuento (volumen 3–5: 5 %, 6+: 10 %, cliente frecuente: 5 %, tope 15 %); + traslado; + IGV 18 %. Margen mínimo 25 % (sin contar traslado).

## Registro de revisión

| Fecha | Revisor | Decisión | Comentario |
| --- | --- | --- | --- |
| | | | |
