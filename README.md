<div align="center">

# ⚡ MYD Controles Industriales · Cotizador Agéntico

**Sistema multiagente de automatización de cotizaciones y agendamiento técnico para MYD Controles Industriales S.R.L.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![AWS Bedrock](https://img.shields.io/badge/AWS-Bedrock%20AgentCore-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)](https://aws.amazon.com/bedrock/)
[![MCP](https://img.shields.io/badge/Protocol-MCP-6E40C9?style=for-the-badge)](https://modelcontextprotocol.io/)

*Proyecto Integrador · Automatización Inteligente de Procesos · UPAO 2026-20 · Datos ficticios*

</div>

---

## 📋 ¿Qué resuelve?

El sistema automatiza el ciclo completo de cotización de servicios de mantenimiento industrial (`P01 + P02`) y agendamiento de visitas técnicas (`P03`): recibe solicitudes (correo, web o texto), extrae datos estructurados mediante LLM, calcula precios de forma determinista en código (`Decimal`), **pausa el flujo para aprobación humana (HITL)**, genera el PDF corporativo con plantilla única y agenda la visita técnica.

| Antes (Proceso manual) | Con el Cotizador Agéntico |
|---|---|
| ~60 cotizaciones/mes elaboradas manualmente en Excel | Borrador automático en segundos, validado por un aprobador humano |
| Moneda, validez, numeración inconsistentes y errores `#REF!` / `"Pág. 03 de 02"` | Plantilla única en ReportLab, cálculo exacto en `Decimal`, correlativo atómico `DT-26-###` |
| Diferencias de precio respecto a tarifa de lista sin justificación | Capa de decisión determinista con umbrales y alertas automáticas |
| Sin trazabilidad de cambios ni aprobaciones | Checkpointer SQLite persistente, bitácora por tenant y trazas opcionales en LangSmith |

---

## 🏗️ Arquitectura del Sistema

### 1. Vista General de Componentes

```mermaid
flowchart LR
  C["Cliente<br/>Correo · Web · Texto"] --> P["Panel Web (React + FastAPI)<br/>o Streamlit"]
  P --> S["servicio.py<br/>Fachada Multi-Tenant"]
  S --> G["Grafo LangGraph<br/>P01+P02 · P03"]
  G --> X["Extractor LCEL<br/>LLM + Salida Estructurada"]
  G --> D["Capa de Decisión<br/>Umbrales Deterministas"]
  G --> K[("Checkpointer SQLite<br/>Estado Persistente")]
  G --> H{{"Aprobación Humana<br/>interrupt_before (HITL)"}}
  G --> R[("Registro SQLite<br/>Eventos · Correlativos")]
  M["Servidor MCP<br/>Herramientas + Testigo"] --> S
  A["Agente MCP · Deep Agent<br/>Supervisor + Subagentes"] --> M
```

### 2. Flujo del Grafo de Cotización (`P01 + P02` con HITL)

```mermaid
flowchart TD
  S(("Inicio")) --> extraer["extraer (LCEL / local)"]
  extraer --> decidir{"decidir (umbrales)"}
  decidir -->|PEDIR_DATOS| pedir_datos --> F(("Fin"))
  decidir -->|ESCALAR| escalar --> F
  decidir -->|borrador| verificar_duplicado{"verificar_duplicado"}
  verificar_duplicado -->|duplicado| F
  verificar_duplicado -->|nuevo| borrador --> R[/"revision_humana · PAUSA HITL"/]
  R -->|aprobado| enviar["enviar (PDF + correo)"] --> F
  R -->|"ajuste de precios (máx. 3)"| ajustar --> R
  R -->|rechazado| rechazar --> F
  R -->|límite de ajustes| escalar_revision --> F
```

---

## 🛠️ Stack Tecnológico

| Capa | Tecnologías |
|---|---|
| **Orquestación y Agentes** | `LangGraph`, `LangChain`, `DeepAgents`, `MCP` (`mcp`, `langchain-mcp-adapters`) |
| **Modelos LLM** | `Google Gemini` (`gemini-2.5-flash`), `Anthropic Claude`, `Amazon Bedrock`, o extractor determinista `local` sin API key |
| **Backend y API** | `FastAPI`, `Uvicorn`, `Pydantic v2`, `PyJWT` (autenticación por roles), `ReportLab` (PDF), `OpenPyXL` (Excel) |
| **Frontend** | `React 18`, `TypeScript`, `Vite 6`, `Tailwind CSS v4`, `Recharts`, `Lucide Icons` (+ panel alternativo en `Streamlit`) |
| **Persistencia y Cloud** | `SQLite` (local/prototipo) → `AWS Bedrock AgentCore`, `Aurora Serverless v2`, `S3`, `Cognito`, `CloudWatch` |
| **Integraciones** | `Gmail API`, `Google Calendar API`, `Google Cloud Pub/Sub`, `LangSmith` |
| **Calidad y Testing** | `pytest`, `ruff`, suite propia de evaluaciones (`evals/`) |

---

## 📁 Estructura del Repositorio

```text
proyectoAutomatizacionMyd/
└── myd-cotizador/
    ├── app.py                        # Panel alternativo en Streamlit
    ├── Makefile                      # Atajos de ejecución, pruebas y build
    ├── requirements.txt              # Dependencias Python
    ├── .env.example                  # Plantilla de variables de entorno
    ├── src/myd/                      # Núcleo del sistema
    │   ├── api/                      # API REST FastAPI (main, usuarios, reportes)
    │   ├── agentes/                  # Deep Agent, Agente MCP y herramientas @tool
    │   ├── integraciones/            # Gmail, Google Calendar, OAuth2 y Pub/Sub
    │   ├── graph.py                  # Grafos LangGraph (P01+P02 y P03)
    │   ├── servicio.py               # Fachada multi-tenant, thread_id y HITL
    │   ├── pricing.py                # Cálculo financiero exacto con Decimal
    │   ├── decision.py               # Reglas y umbrales deterministas
    │   ├── contratos.py              # Esquemas Pydantic con validación cruzada
    │   ├── registro.py               # Persistencia SQLite (cotizaciones, testigos, eventos)
    │   ├── pdf.py                    # Generador de cotizaciones PDF
    │   └── mcp_server.py             # Servidor MCP por stdio
    ├── web/                          # Frontend React + TypeScript + Tailwind + Vite
    ├── deploy/agentcore/             # Despliegue en AWS Bedrock AgentCore (Dockerfile ARM64 + main.py)
    ├── scripts/                      # Scripts CLI (api, demo, sembrar_bd, autorizar_google, escuchar_gmail)
    ├── decision/                     # Umbrales de decisión protegidos
    ├── bpmn/                         # Diagramas BPMN 2.0 (P01, P02, P03)
    ├── data/                         # Catálogo, tarifas, condiciones y datos semilla
    ├── evals/                        # Suite de evaluación 60/25/15
    ├── costos/                       # Calculadora de ROI, TCO a 3 años, VAN y sensibilidad
    ├── docs/                         # Arquitectura, planes y documentación SDD
    └── tests/                        # Suite de pruebas automatizadas (pytest)
```

---

## 💻 Despliegue Local (Paso a Paso)

Todos los comandos se ejecutan dentro de la carpeta `myd-cotizador/`.

### 1. Clonar e instalar dependencias

```bash
git clone https://github.com/MauricioF68/proyectoAutomatizacionMyd.git
cd proyectoAutomatizacionMyd/myd-cotizador

# Crear y activar entorno virtual
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

# Instalar dependencias Python
pip install -r requirements.txt

# Copiar variables de entorno
copy .env.example .env      # Windows
# cp .env.example .env      # Linux / macOS
```

> [!TIP]
> **Modo sin API Keys:** Por defecto `.env` trae `MYD_MODELO=local`, `MYD_CORREO=simulado` y `MYD_CALENDARIO=simulado`. Puedes probar todo el sistema, correr pruebas y levantar la interfaz sin configurar credenciales externas.

### 2. Inicializar base de datos y datos de demostración

```bash
# Crea/recarga la base de datos (servicios, tarifas, zonas, clientes, técnicos)
python scripts/sembrar_bd.py

# (Opcional) Carga correos y cotizaciones de demostración en modo simulado
python scripts/demo.py
```

### 3. Configurar seguridad básica en `.env` (para la API Web)

Antes de levantar la API FastAPI, define en `.env` una clave JWT y los usuarios iniciales:

```env
MYD_JWT_SECRETO=genera-una-clave-larga-y-aleatoria-aqui
MYD_USUARIOS_INICIALES=admin:administrador:CambiarEsta123,aprobador:aprobador:CambiarEsta123,ventas:vendedor:CambiarEsta123
```

### 4. Ejecutar la aplicación

#### Opción A: Modo Desarrollo (API + Frontend con Hot Reload)
Abre dos terminales en `myd-cotizador/`:

```bash
# Terminal 1: API FastAPI en http://localhost:8010
python scripts/api.py
```

```bash
# Terminal 2: Frontend React (Vite) en http://localhost:5173
cd web
npm install
npm run dev
```

#### Opción B: Modo Producción Local (Servidor único)
Compila el frontend React para que FastAPI lo sirva directamente desde `web/dist`:

```bash
cd web
npm install
npm run build
cd ..

# Inicia API + UI unificados en http://localhost:8010
python scripts/api.py
```

#### Opción C: Panel Streamlit o Servidor MCP
```bash
# Panel clásico en Streamlit
streamlit run app.py

# Servidor MCP por stdio (Linux/macOS: PYTHONPATH=src python -m myd.mcp_server)
set PYTHONPATH=src && python -m myd.mcp_server
```

---

## 🔌 Configuración de Integraciones Reales (Opcional)

Para conectar **LLM real (Gemini / Claude)**, **Gmail** y **Google Calendar**:

1. **API Key del LLM:** Obtén tu clave en Google AI Studio o Anthropic y actualiza `.env`:
   ```env
   MYD_MODELO=google_genai:gemini-2.5-flash
   GOOGLE_API_KEY=tu_clave_aqui
   # Respaldo opcional:
   # MYD_MODELOS_RESPALDO=anthropic:claude-sonnet-5-5
   # ANTHROPIC_API_KEY=tu_clave_aqui
   ```
2. **Google Cloud (Gmail + Calendar + Pub/Sub):**
   - Crea un proyecto en [Google Cloud Console](https://console.cloud.google.com) y habilita **Gmail API**, **Google Calendar API** y **Cloud Pub/Sub API**.
   - Descarga las credenciales OAuth2 (*App de escritorio*) como `myd-cotizador/secretos/credentials.json`.
   - En Pub/Sub, crea el tema `myd-gmail` con la suscripción pull `myd-gmail-sub` y otorga el rol **Publicador de Pub/Sub** a `gmail-api-push@system.gserviceaccount.com`.
3. **Actualiza `.env` y autoriza:**
   ```env
   MYD_CORREO=gmail
   MYD_CALENDARIO=google
   MYD_GCP_PROYECTO=tu-id-de-proyecto-gcp
   ```
   ```bash
   # Autoriza una sola vez (genera secretos/token.json)
   python scripts/autorizar_google.py

   # Inicia el listener de correos en tiempo real (terminal dedicada)
   python scripts/escuchar_gmail.py
   ```

> 📖 Guía paso a paso completa en [`myd-cotizador/docs/sdd/iteracion-3/06_guia_integraciones.md`](myd-cotizador/docs/sdd/iteracion-3/06_guia_integraciones.md).

---

## ☁️ Despliegue en la Nube (AWS Bedrock AgentCore)

El sistema está preparado para desplegarse como contenedor serverless en **Amazon Bedrock AgentCore Runtime** (`linux/arm64`, puerto `8080`) sin modificar la lógica del grafo LangGraph.

### Arquitectura Objetivo en AWS

```mermaid
flowchart LR
  U["Usuario MYD"] --> CF["CloudFront + S3<br/>Frontend React"]
  CF --> APIGW["API Gateway<br/>REST :443"]
  APIGW --> COG["Amazon Cognito<br/>Claim tenant_id"]
  APIGW --> L["AWS Lambda<br/>Proxy invoke_agent_runtime"]
  L --> AC["Bedrock AgentCore Runtime<br/>Contenedor ARM64 :8080"]
  AC --> BR["Amazon Bedrock<br/>Modelos LLM"]
  AC --> MEM["AgentCore Memory<br/>Checkpointer"]
  AC --> GW["AgentCore Gateway<br/>Servidor MCP"]
  GW --> DB[("Aurora Serverless v2<br/>RLS por tenant_id")]
  AC --> S3[("Amazon S3<br/>PDF e .ics por tenant")]
  AC --> CW["CloudWatch Logs"]
```

### Paso 1: Prerrequisitos en AWS
1. Tener AWS CLI configurado y autenticado:
   ```bash
   aws sts get-caller-identity
   ```
2. Habilitar acceso a los modelos requeridos en **Amazon Bedrock** en la región de despliegue (por defecto `us-west-2`).
3. Contar con permisos IAM de AgentCore (`BedrockAgentCoreFullAccess`) y configurar en entorno:
   ```env
   MYD_MODELO=bedrock_converse:<id-del-modelo>
   ```

### Paso 2: Prueba Local del Entrypoint y Contenedor Docker

```bash
# Instalar toolkit de AgentCore
pip install bedrock-agentcore bedrock-agentcore-starter-toolkit

# 1. Probar el servidor local de AgentCore (puerto 8080)
python deploy/agentcore/app/main.py

# 2. En otra terminal, probar el contrato POST /invocations
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"accion":"cotizar","texto":"Cliente Agro S.A.C. RUC 20000000001 mantenimiento de tablero"}'
```

También puedes construir la imagen Docker `linux/arm64` directamente desde `myd-cotizador/`:

```bash
docker build -f deploy/agentcore/Dockerfile -t myd-cotizador .
docker run -p 8080:8080 -e MYD_MODELO=local myd-cotizador
```

### Paso 3: Configurar, Desplegar e Invocar en AWS

```bash
# 1. Configurar el runtime (crea rol IAM y memoria STM / STM+LTM)
agentcore configure -e deploy/agentcore/app/main.py -r us-west-2

# 2. Desplegar en AWS y verificar estado
agentcore deploy
agentcore status

# 3. Invocar el agente desplegado
agentcore invoke '{"accion":"pendientes","tenant_id":"myd-guadalupe"}'

# 4. Limpiar recursos al finalizar pruebas (evita costos)
agentcore destroy
```

### Consideraciones para Producción en AWS
- **Checkpointer:** Reemplazar `SqliteSaver` por **AgentCore Memory** o `PostgresSaver` (Aurora Serverless v2), ya que `/tmp` en el contenedor es efímero.
- **Base de datos y Multi-tenencia:** Migrar `salida/myd.db` a **Aurora Serverless v2** con *Row-Level Security (RLS)* por `tenant_id`. En producción, el `tenant_id` proviene del token de **Cognito** validado en API Gateway, nunca del cuerpo JSON.
- **Almacenamiento de artefactos:** Guardar PDFs e `.ics` en **Amazon S3** bajo prefijos por tenant (`salida/<tenant_id>/`).
- **Logs:** Monitorear en CloudWatch bajo `/aws/bedrock-agentcore/runtimes/{agent-id}-DEFAULT`.

---

## 🧪 Pruebas, Evaluaciones y Análisis Financiero

Ejecuta los comandos desde `myd-cotizador/`:

| Comando | Descripción |
|---|---|
| `python -m pytest -q` | Ejecuta la suite completa de pruebas unitarias e integración (precios, catálogo, API, HITL, MCP, aislamiento multi-tenant) |
| `ruff check src tests evals scripts app.py` | Verificación de estilo y linting |
| `python evals/run_evals.py --version prueba --base evals/resultados/v2.json` | Corre la suite de evaluación (60/25/15) comparada contra la línea base |
| `python costos/calculadora.py` | Calcula TCO a 3 años, ROI, periodo de recuperación, VAN (12%) y análisis de sensibilidad |

---

## 👥 Equipo

| Integrante | Rol |
|---|---|
| **Terrones Alayo, Mauricio Fabian** | Analista de proceso |
| **Sandoval Vargas, Robert** | Calidad y gobernanza |
| **Lescano Sempertegui, Juan Pablo** | Arquitecto / desarrollador |
| **Carranza Castillo, Cristian David** | Rotativo |

**Docente:** Dr. Luis Vladimir Urrelo Huiman
