# Iteración 2 · Costos: ROI, TCO, recuperación y VAN

Calculado con `python costos/calculadora.py` (método de la sesión 13). **Todos los valores son supuestos ilustrativos**
en `costos/supuestos.json`: reemplazarlos con la línea base medida en MYD y las tarifas vigentes antes de presentar.

## Supuestos
| Supuesto | Valor |
|---|---|
| Cotizaciones al mes | 60 |
| Minutos por cotización: hoy / con agentes | 60 / 10 |
| Costo de la hora administrativa | USD 9 |
| Retrabajos al mes | 6 × 1.5 h |
| Factor de recuperación (hora liberada que se reasigna) | 50 % |
| Tokens por cotización (entrada / salida) | 2 500 / 400 |
| Nube fija | USD 25 al mes |
| Implementación | 280 h del equipo |
| Operación | 5 h al mes + USD 300 al año de soporte y FinOps |

## Resultado (escenario base)
| Medida | Valor |
|---|---|
| Costo de inferencia por cotización | USD 0.00175 |
| TCO a 3 años | USD 5 943.78 |
| Beneficio bruto anual | USD 6 372.00 (708 h) |
| Beneficio neto anual (× 50 %) | USD 3 186.00 |
| ROI año 1 | −13.0 % |
| ROI en régimen (año 2 en adelante) | 179.2 % |
| Recuperación | 14.8 meses |
| VAN (12 %, 3 años) | USD 2 391.12 |

## Sensibilidad sobre el factor de recuperación
| Escenario | Factor | ROI año 1 | Recupera | VAN |
|---|---|---|---|---|
| Conservador | 30 % | −47.8 % | 39.3 meses | USD −669.77 |
| Base | 50 % | −13.0 % | 14.8 meses | USD 2 391.12 |
| Optimista | 65 % | 13.1 % | 10.1 meses | USD 4 686.79 |

**Conclusión honesta:** la nube y el modelo son casi irrelevantes en el costo (menos de USD 1.30 al año en inferencia);
el proyecto se juega en la implementación y en si MYD reasigna de verdad las horas liberadas. Con 50 % de recuperación
se paga en poco más de un año y crea valor (VAN positivo).

Beneficios estratégicos (no entran al ROI): respuesta al cliente en minutos, cero errores de formato, trazabilidad
completa y capacidad de atender más solicitudes sin contratar.

## Palancas FinOps
Un modelo por rol (ligero para extraer), caché de prompt para la instrucción de 6 bloques, límite de iteraciones,
etiquetado por tenant y `agentcore destroy` de los entornos de prueba.
