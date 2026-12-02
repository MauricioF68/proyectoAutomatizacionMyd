# Iteración 1 · Mapeo de procesos

Los procesos To-Be están en BPMN 2.0 en [bpmn/](../../../bpmn/) (`P01_recepcion`, `P02_cotizacion`, `P03_aceptacion`).
El BPMN es el contrato: ningún nodo del grafo existe si no está en el diagrama.

| Proceso | Disparador | Desenlaces | Nodos del grafo | HITL |
|---|---|---|---|---|
| P01 Recepción | correo, WhatsApp o web | pide datos · escala obra · pasa a P02 | `extraer`, `decidir`, `pedir_datos`, `escalar` | No |
| P02 Cotización | solicitud válida | enviada · ajustada · rechazada · escalada | `verificar_duplicado`, `borrador`, `revision_humana`, `ajustar`, `enviar`, `rechazar`, `escalar_revision` | Sí, antes de enviar |
| P03 Aceptación y agenda | respuesta del cliente con DT-26-### | agendada · no confirmada · sin cotización | `interpretar_aceptacion`, `agendar` | Sí, antes de agendar |

## Línea base (completar con datos medidos de MYD)
| Indicador | Hoy (medido) | Objetivo | Cómo se mide |
|---|---|---|---|
| Cotizaciones por mes | ~60 | 60 | Registro de MYD |
| Minutos por cotización | ___ | ≤ 10 | Cronometrar 10 cotizaciones |
| Errores de formato por mes | ___ | 0 | Revisión de PDFs emitidos |
| Cotizaciones sin seguimiento | ___ | 0 | Estados en `salida/myd.db` |

Los procesos fuera del grafo: el temporizador de 48 h de seguimiento requiere un programador externo (EventBridge en AWS)
y las tareas del técnico en campo no se automatizan.

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| | Asistente de código | | |
