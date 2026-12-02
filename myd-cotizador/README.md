# MYD Controles Industriales · Cotizador agéntico

Sistema multiagente que automatiza la cotización de servicios de mantenimiento de **MYD Controles Industriales S.R.L.**
(Guadalupe, La Libertad): recibe la solicitud del cliente, extrae los datos con un modelo de lenguaje, calcula el precio
en código, pide **aprobación humana** dentro del grafo, genera el PDF con plantilla única y agenda la visita técnica.

> Proyecto integrador · Automatización Inteligente de Procesos · UPAO 2026-20 · Datos ficticios.

## Qué resuelve
| Antes (línea base, `docs/PLAN.md`) | Con el cotizador |
|---|---|
| ~60 cotizaciones al mes hechas a mano en Excel | Borrador automático en segundos, aprobado por una persona |
| Moneda, validez, pago y numeración inconsistentes; "Pág. 03 de 02"; celdas `#REF!` | Plantilla única, `Decimal`, correlativo `DT-26-###` atómico, paginación correcta |
| Precio de venta distinto del de lista sin explicación | Alerta automática y revisión completa |
| Sin rastro de decisiones | Bitácora de eventos y trazas por nodo (LangSmith opcional) |

## Arquitectura
```mermaid
flowchart LR
  C[Cliente<br/>correo · WhatsApp · web] --> P[Panel Streamlit / API]
  P --> S[servicio.py<br/>fachada con tenant]
  S --> G[Grafo LangGraph<br/>P01+P02 · P03]
  G --> X[Extractor LCEL<br/>modelo + salida estructurada]
  G --> D[Capa de decisión<br/>umbrales deterministas]
  G --> K[(Checkpointer SQLite<br/>persistente)]
  G --> H{{Aprobación humana<br/>interrupt_before}}
  G --> R[(Registro y eventos<br/>SQLite por tenant)]
  M[Servidor MCP<br/>dos pasos con testigo] --> S
  A[Agente MCP · Deep Agent<br/>supervisor + 2 subagentes] --> M
  A --> S
```
Detalle de componentes, vista AWS y decisiones en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md).

### Grafo de cotización (P01 + P02)
```mermaid
flowchart TD
  S((inicio)) --> extraer --> decidir
  decidir -->|PEDIR_DATOS| pedir_datos --> F((fin))
  decidir -->|ESCALAR| escalar --> F
  decidir -->|borrador| verificar_duplicado
  verificar_duplicado -->|duplicado| F
  verificar_duplicado --> borrador --> R[/revision_humana · PAUSA HITL/]
  R -->|aprobado| enviar --> F
  R -->|ajuste de precios, máx. 3| ajustar --> R
  R -->|rechazado| rechazar --> F
  R -->|límite de ajustes| escalar_revision --> F
```

## Cómo se aplica cada sesión del curso
| Sesión | Dónde está en el código |
|---|---|
| S5 · Agente con LangChain y MCP | `src/myd/mcp_server.py` (recursos, herramientas con "NO USAR", errores con `que_hacer`, dos pasos con testigo, RUC enmascarado, registro de invocaciones), `src/myd/agentes/agente_mcp.py` |
| S6 · Desarrollo agéntico | `CLAUDE.md` (constitución), `AGENTS.md`, `.claude/hooks/`, skill `/agente-nuevo`, BPMN como contrato, arquitectura v2 con capa de decisión |
| S9 · Multiagente con LangGraph | `src/myd/contratos.py` (Pydantic con validación cruzada), `graph.py` (estado, aristas condicionales, HITL) |
| S10 · Estado, persistencia y observabilidad | Checkpointer SQLite, reanudación desde otro proceso, idempotencia, trazas por nodo (`observabilidad.py`), p95 en la suite |
| S11 · Deep Agents y prompts | `src/myd/agentes/deep_agent.py` (plan, subagentes, 4 límites), `prompts.py` (6 bloques + delimitación), `evals/` (40 casos 60/25/15, umbral 2 p.p.) |
| S12 · Despliegue en AWS | `deploy/agentcore/` (entrypoint, Dockerfile ARM64, guía), multi-tenencia por `tenant_id` |
| S13 · ROI y TCO | `costos/calculadora.py` y `costos/supuestos.json` (TCO 3 años, ROI, recuperación, VAN 12 %, sensibilidad) |

## Instalación
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Linux/Mac: cp .env.example .env
```
Sin clave de API el sistema funciona con el extractor determinista (`MYD_MODELO=local`). Para usar un modelo real,
defina `MYD_MODELO` (por ejemplo `google_genai:gemini-2.5-flash`) y su clave en `.env`.

## Comandos
| Comando | Qué hace |
|---|---|
| `python -m pytest -q` | 78 pruebas: precios, catálogo, clasificador, bandeja, Gmail y Calendar simulados, API, HITL, MCP |
| `python evals/run_evals.py --version prueba --base evals/resultados/v2.json` | Suite v2 (49 casos + 25 correos) comparada contra la versión anterior |
| `python scripts/sembrar_bd.py` | Crea o recarga la base de datos de cotización (servicios, tarifas, zonas, clientes, técnicos) |
| `python scripts/api.py` | API FastAPI en http://localhost:8010 (también sirve la interfaz si `web/dist` existe) |
| `cd web && npm install && npm run dev` | Interfaz React en http://localhost:5173 |
| `python scripts/demo.py` | Carga datos de demostración con correo y calendario simulados |
| `python scripts/autorizar_google.py` | Autoriza Gmail y Calendar una vez (crea `secretos/token.json`) |
| `python scripts/escuchar_gmail.py` | Lee cada correo apenas llega (Pub/Sub) con revisión de respaldo cada 15 min |
| `streamlit run app.py` | Panel anterior (se mantiene) |
| `python -m myd.mcp_server` (con `PYTHONPATH=src`) | Servidor MCP por stdio |
| `python costos/calculadora.py` | ROI, TCO, VAN y sensibilidad |

Conectar Gmail, Calendar y el modelo real: ver [docs/sdd/iteracion-3/06_guia_integraciones.md](docs/sdd/iteracion-3/06_guia_integraciones.md).

## Estructura
```
app.py                    panel Streamlit
src/myd/
  config.py               configuración por variables de entorno
  contratos.py            contratos Pydantic entre componentes
  prompts.py              instrucciones de 6 bloques con delimitación
  llm.py                  único punto que crea modelos (LCEL + respaldo)
  pricing.py              cálculo en Decimal
  decision.py             política de decisión (umbrales)
  graph.py                grafos LangGraph P01+P02 y P03
  servicio.py             fachada: tenant, thread_id, HITL, límites
  registro.py             SQLite: cotizaciones, correlativos, eventos, testigos
  observabilidad.py       trazas por nodo y configuración LangSmith
  pdf.py                  plantilla única de cotización
  mcp_server.py           servidor MCP
  agentes/                Deep Agent, agente MCP y herramientas @tool
decision/umbrales.py      umbrales protegidos por hook
bpmn/                     procesos P01, P02, P03 (BPMN 2.0)
data/                     catálogo, condiciones y casos de prueba ficticios
evals/                    suite 60/25/15 y resultados
costos/                   calculadora de ROI y TCO
deploy/agentcore/         despliegue en Amazon Bedrock AgentCore
docs/                     plan, arquitectura y artefactos SDD
tests/                    pruebas automatizadas
```

## Equipo
| Integrante | Rol |
|---|---|
| Terrones Alayo, Mauricio Fabian | Analista de proceso |
| Sandoval Vargas, Robert | Calidad y gobernanza |
| Lescano Sempertegui, Juan Pablo | Arquitecto / desarrollador |
| Carranza Castillo, Cristian David | Rotativo |

Docente: Dr. Luis Vladimir Urrelo Huiman.
