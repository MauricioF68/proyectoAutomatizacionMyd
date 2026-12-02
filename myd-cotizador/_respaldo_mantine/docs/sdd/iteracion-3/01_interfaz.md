# Iteración 3 · Interfaz web (React) y reportería de gestión

## Motivo
El panel Streamlit (`app.py`) cubre el flujo completo pero sirve solo para demos: no tiene login por usuario,
roles, ni reportes de gestión. El equipo decidió **mantener el backend en Python** y agregar:

1. Una **API HTTP delgada** (FastAPI) sobre `servicio.py`, que sigue siendo la única puerta de entrada.
2. Una **interfaz en React** (Vite + TypeScript + Mantine) que consume esa API.
3. **Reportería**: cuántas solicitudes llegaron, cuántas se aprobaron, rechazaron o escalaron, montos y tendencia.

Se descartó Laravel: agregaría un segundo backend y otro lenguaje sin resolver nada que Python no resuelva
(ver conversación del 2026-12-01).

## Especificación

### API (`src/myd/api/`)
| Método y ruta | Rol mínimo | Llama a |
|---|---|---|
| `POST /api/login` | — | `api/auth.py` (usuario + contraseña → token) |
| `GET /api/yo` | cualquiera | datos del usuario del token |
| `GET /api/catalogo` | cualquiera | `pricing.cargar_catalogo` (solo lectura) |
| `GET /api/cotizaciones` | cualquiera | `registro.listar` |
| `GET /api/cotizaciones/{numero}` | cualquiera | `registro.obtener` + `registro.eventos` |
| `GET /api/cotizaciones/{numero}/pdf` | cualquiera | archivo PDF generado |
| `POST /api/solicitudes` | vendedor | `servicio.procesar_solicitud` |
| `GET /api/pendientes` | cualquiera | `servicio.pendientes` |
| `POST /api/cotizaciones/{numero}/revision` | aprobador | `servicio.revisar_cotizacion` |
| `POST /api/aceptaciones` | vendedor | `servicio.procesar_aceptacion` |
| `GET /api/agenda` | cualquiera | cotizaciones aceptadas + fecha propuesta |
| `POST /api/cotizaciones/{numero}/agenda` | aprobador | `servicio.confirmar_agenda` |
| `GET /api/eventos` | cualquiera | `registro.eventos` |
| `GET /api/reportes/resumen?desde&hasta` | aprobador | `reportes.resumen` |
| `GET /api/reportes/cotizaciones.csv?desde&hasta` | aprobador | `reportes.exportar_csv` |
| `GET /api/calidad` | cualquiera | `evals/resultados/*.json` |

Roles: `vendedor` < `aprobador` < `admin` (cada rol incluye los permisos del anterior).

### Reglas que la API respeta
- **Invariante 3**: el aprobador que se registra es el usuario del token, no un texto libre.
- **Invariante 11**: el `tenant_id` sale del token firmado, nunca del cuerpo de la petición.
- **Invariante 12**: la clave que firma los tokens vive en `.env` (`MYD_API_SECRETO`). Las contraseñas se
  guardan como hash PBKDF2 con sal, nunca en texto plano.
- **Invariante 8**: `servicio.procesar_solicitud` registra ahora el evento `solicitud_recibida` con su resultado,
  para que la reportería cuente también las solicitudes escaladas, incompletas o duplicadas (que no generan número).
- **Invariante 2**: los montos de los reportes se suman con `Decimal` en `reportes.py`; la interfaz solo los muestra.

### Reportería (`src/myd/reportes.py`)
- Embudo: recibidas → borradores → aprobadas (enviadas) → aceptadas → agendadas.
- Resultados: aprobadas, rechazadas, escaladas, datos incompletos, duplicadas, pendientes.
- Tasa de aprobación = aprobadas / (aprobadas + rechazadas).
- Montos (USD con IGV): cotizado, aprobado, ticket promedio aprobado.
- Series por mes, por tipo de revisión (rápida / completa), top clientes y top paquetes.
- Exportación CSV de las cotizaciones del rango.

### Interfaz (`web/`)
Pantallas: Inicio (indicadores), Nueva solicitud, Bandeja de aprobación, Aceptación y agenda,
Registro y trazabilidad, Reportes, Calidad. Streamlit se mantiene en paralelo hasta que React lo cubra todo.

## Plan
1. `reportes.py` + evento `solicitud_recibida` + tests.
2. API FastAPI con autenticación y roles + tests.
3. Frontend React con todas las pantallas.
4. Verificación en navegador con datos ficticios.

## Tareas
| # | Tarea | Estado |
|---|---|---|
| T17 | `reportes.py` y evento `solicitud_recibida` | Hecho |
| T18 | API FastAPI + autenticación + roles | Hecho |
| T19 | Tests de API y reportes | Hecho |
| T20 | Frontend React | Hecho |
| T21 | Verificación de punta a punta en navegador | Hecho |
| T22 | Retirar Streamlit o dejarlo solo para demos | Pendiente (decisión del equipo) |

## Cómo ejecutarlo
```
pip install -r requirements.txt
python -m myd.api.usuarios crear admin --rol admin        # pide la contraseña
make api      # http://localhost:8000  (docs en /docs)
make web      # http://localhost:5173
```
Antes, en `web/`: `npm install` (una sola vez). Si el puerto 8000 está ocupado, levanta la API con otro
`--port` y arranca el frontend con `MYD_API_URL=http://localhost:<puerto>`.

## Validación (2026-12-01)
- `pytest`: 39 pruebas pasan (33 anteriores + 6 nuevas en `tests/test_api.py`).
- Evals: exactitud global 97.5 % (sin cambio; la lógica de cotización no se tocó).
- Navegador, con datos ficticios: login, inicio, bandeja (ajuste de precio → recálculo en servidor, alerta de precio
  distinto a lista y paso a revisión completa → aprobación con PDF), agenda, registro y reportes.

## Registro de revisión
| Fecha | Propuesto por | Corrección del equipo | Aprobó |
|---|---|---|---|
| 2026-12-01 | Asistente de código | Mantener backend en Python; React en vez de Laravel; agregar reportería | |
