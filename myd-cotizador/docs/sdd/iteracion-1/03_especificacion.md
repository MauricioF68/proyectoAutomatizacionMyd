# Iteración 1 · Especificación

## 1. Responsabilidades: agente o herramienta (S9)
C1 especialización incompatible · C2 aislamiento de contexto · C3 frontera de permisos.

| Responsabilidad | C1 | C2 | C3 | Decisión | Implementación |
|---|---|---|---|---|---|
| Entender la solicitud libre del cliente | Sí (lenguaje natural) | Sí (texto no confiable aislado) | No | **Agente** (extractor) | `llm.py` con salida estructurada |
| Buscar el paquete en el catálogo | No | No | No | Herramienta | `pricing.buscar_paquete` |
| Calcular subtotal, IGV y total | No | No | No | Herramienta determinista | `pricing.calcular` (Decimal) |
| Decidir el nivel de revisión | No | No | No | Política determinista | `decision.py` |
| Generar el PDF | No | No | Sí (escribe documentos) | Herramienta con HITL | `pdf.py`, nodo `enviar` |
| Interpretar la aceptación y proponer agenda | Sí | No | Sí (escribe en agenda) | Nodo + HITL (iteración 2: subagente operativo) | `graph.py` P03 |

Resultado: 1 agente y 5 herramientas en la iteración 1; sin sobredescomposición.

## 2. Topología
Secuencial con ramas (supervisor determinista): las etapas son fijas (extraer → validar → calcular → aprobar → emitir).
Riesgo: un error de extracción se propaga. Mitigación: contrato Pydantic + umbrales de confianza + revisión humana.

## 3. Contratos (`src/myd/contratos.py`)
| Contrato | Campos clave | Validación |
|---|---|---|
| `Extraccion` | empresa, ruc, items[], es_obra, confianza, observaciones | RUC de 11 dígitos; obra ⇒ confianza ≤ 0.5 (cruzada) |
| `Item` | equipo ∈ {variador, tablero}, servicio ∈ {preventivo, correctivo}, potencia, cantidad 1–50 | enumerados cerrados |
| `Linea` / `Totales` | precios Decimal > 0 | subtotal + IGV = total (cruzada) |
| `Aprobacion` | aprobado, aprobador, feedback, precios | aprobador obligatorio |

## 4. Acciones por irreversibilidad e intervención humana
| Acción | Casos de 100 (estimado) | Irreversibilidad | HITL |
|---|---|---|---|
| Extraer y calcular | 100 | Ninguna | No |
| Crear borrador | ~70 | Baja (interno) | No |
| Enviar cotización al cliente | ~25 de 100 llegan aprobadas por día de bandeja | Alta (compromete precio) | **Sí** |
| Agendar visita | ~15 | Alta (bloquea técnico) | **Sí** |

La pausa está en enviar y en agendar. Interrumpe solo los borradores (≈ 25–30 % de las entradas, el resto se resuelve
como pedido de datos, duplicado o escalamiento). Mensaje al autorizador: acción exacta, efecto, motivo de la detención,
caso original y dos opciones (aprobar / ajustar o rechazar) — ver la bandeja del panel.

## 5. Capacidades MCP (S5)
| Capacidad | Primitiva | Anotaciones |
|---|---|---|
| `myd://catalogo`, `myd://condiciones` | Recurso | solo lectura |
| `buscar_paquete`, `consultar_cotizacion`, `listar_pendientes` | Herramienta | solo lectura, idempotente |
| `solicitar_cotizacion`, `registrar_aceptacion` | Herramienta | modifica registro, no destructiva |
| `proponer_envio` → `ejecutar_envio`, `proponer_agenda` → `ejecutar_agenda` | Herramienta en dos pasos | destructiva, idempotente por testigo |

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| | Asistente de código | | |
