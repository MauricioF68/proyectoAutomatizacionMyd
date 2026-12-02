# Arquitectura

## 1. Vista de componentes (independiente del proveedor)
Seis componentes desplegables, cada uno con sus interfaces (S12).

```mermaid
flowchart LR
  subgraph Sistema["Sistema MYD Cotizador"]
    PORTAL["«component» Panel de operación<br/>IConsulta · HTTPS"]
    ACCESO["«component» Puerta de acceso<br/>IAPI · REST :443 + token con tenant_id"]
    ORQ["«component» Orquestador de agentes<br/>IInvocacion · grafo LangGraph"]
    MODELO["«component» Motor de razonamiento<br/>IModelo · SDK del proveedor"]
    HERR["«component» Servidor de herramientas MCP<br/>IHerramientas · MCP stdio/HTTP"]
    DATOS["«component» Almacén transaccional<br/>IRegistro · SQL · checkpoints"]
    OBS["«component» Registro de operación<br/>ITrazas"]
  end
  PORTAL --> ACCESO --> ORQ
  ORQ --> MODELO
  ORQ --> HERR --> DATOS
  ORQ --> DATOS
  ORQ --> OBS
```

| Interfaz | La ofrece | La necesita | Forma de llamada |
|---|---|---|---|
| IConsulta | Panel | Usuario | HTTPS |
| IAPI | Puerta de acceso | Panel | REST :443 con token (tenant_id) |
| IInvocacion | Orquestador | Puerta de acceso | invoke (JSON) |
| IModelo | Motor de razonamiento | Orquestador | SDK, salida estructurada |
| IHerramientas | Servidor MCP | Orquestador, agentes | MCP |
| IRegistro | Almacén | Orquestador, MCP | SQL |
| ITrazas | Registro de operación | Orquestador | eventos y trazas |

**Prueba de sustitución:** si el runtime gestionado se cambia por contenedores, solo cambia la línea de implementación
del Orquestador; ninguna interfaz cambia.

## 2. Vista de arquitectura en AWS (despliegue)
```mermaid
flowchart LR
  U[Usuario MYD] --> CF[Amazon CloudFront + S3<br/>panel]
  CF --> APIGW[Amazon API Gateway<br/>REST :443]
  APIGW --> COG[Amazon Cognito<br/>grupo por sede · claim tenant_id]
  APIGW --> L[AWS Lambda<br/>proxy invoke_agent_runtime]
  L --> AC[Bedrock AgentCore Runtime<br/>contenedor ARM64 :8080 · grafo LangGraph]
  AC --> BR[Amazon Bedrock<br/>modelo por rol]
  AC --> MEM[AgentCore Memory<br/>checkpointer]
  AC --> GW[AgentCore Gateway<br/>servidor MCP]
  GW --> DB[(Aurora Serverless v2<br/>RLS por tenant_id)]
  AC --> S3[(Amazon S3<br/>PDF e .ics por tenant)]
  AC --> CW[Amazon CloudWatch<br/>log group por tenant]
  AC --> SM[AWS Secrets Manager]
  ECR[Amazon ECR<br/>imagen] -.-> AC
```

## 3. Matriz de decisión de plataforma (S12)
Pesos acordados por el equipo (ajustar si cambian las prioridades):

| Criterio | Peso | AgentCore | ECS Fargate | Lambda + API GW | EKS |
|---|---|---|---|---|---|
| Tiempo de puesta en marcha | 0.25 | 5 | 3 | 4 | 1 |
| Baja carga operativa | 0.25 | 5 | 3 | 4 | 1 |
| Ejecuciones largas / pausas HITL | 0.15 | 5 | 5 | 2 | 5 |
| Estado y memoria | 0.15 | 5 | 2 | 2 | 2 |
| Observabilidad | 0.10 | 5 | 3 | 3 | 2 |
| Portabilidad | 0.10 | 2 | 4 | 3 | 5 |
| **Total ponderado** | 1.00 | **4.70** | 3.25 | 3.20 | 2.25 |

Con el doble de peso en portabilidad AgentCore sigue ganando; el riesgo de acoplamiento se mitiga porque el grafo
y `servicio.py` no dependen de AWS (solo `deploy/agentcore/app/main.py`).

## 4. Multi-tenencia (S12)
| Capa | Modelo | Mecanismo |
|---|---|---|
| Cómputo | Pool | Un runtime compartido; el tenant viaja en el token, no en el prompt |
| Identidad | — | Cognito: un grupo por sede, claim `tenant_id` |
| Autorización | — | Rol IAM por sesión con condición sobre la etiqueta del tenant |
| Datos | Puente | Aurora con row-level security por `tenant_id` (en el prototipo: filtro obligatorio en `registro.py`) |
| Archivos | Puente | Prefijo S3 por tenant (`salida/<tenant>/`) |
| Trazas | Silo | Un log group por tenant: el costo se atribuye sin estimar |

Prueba en el código: `tests/test_cotizacion.py::test_aislamiento_entre_tenants`.

## 5. Permisos mínimos
| Dependencia | Permiso | Alcance |
|---|---|---|
| Lambda → AgentCore | `InvokeAgentRuntime` | Solo el ARN del runtime MYD |
| Runtime → Bedrock | `InvokeModel` | Solo los modelos usados |
| Runtime → Aurora | Lectura/escritura | Esquema MYD, filtrado por tenant |
| Runtime → S3 | `PutObject`, `GetObject` | Prefijo del tenant |
| Runtime → CloudWatch | `PutLogEvents` | Log group del tenant |
| Agente → herramienta agenda | Escritura solo con testigo | Nunca borrar reservas |
