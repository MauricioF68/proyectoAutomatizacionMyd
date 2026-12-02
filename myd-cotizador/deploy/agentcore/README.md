# Despliegue en Amazon Bedrock AgentCore Runtime

Guía basada en la sesión 12. El grafo LangGraph no cambia: AgentCore lo ejecuta como contenedor serverless.

## Prerrequisitos
1. Cuenta AWS con AWS CLI configurado: `aws sts get-caller-identity`.
2. Acceso al modelo habilitado en Amazon Bedrock en la región (por defecto `us-west-2`).
3. Python 3.10+ y permisos de AgentCore (`BedrockAgentCoreFullAccess`).
4. Variables: `MYD_MODELO=bedrock_converse:<id del modelo>` (o el proveedor elegido).

## Pasos
```bash
pip install bedrock-agentcore bedrock-agentcore-starter-toolkit
# 1. Prueba local del contrato
python deploy/agentcore/app/main.py
curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" \
  -d '{"accion":"cotizar","texto":"Cliente Agro S.A.C. RUC 20000000001 mantenimiento de tablero"}'
# 2. Configurar (crea el rol IAM y pregunta por la memoria STM o STM+LTM)
agentcore configure -e deploy/agentcore/app/main.py -r us-west-2
# 3. Desplegar y esperar a que todo esté activo
agentcore deploy
agentcore status
# 4. Invocar
agentcore invoke '{"accion":"pendientes","tenant_id":"myd-guadalupe"}'
# 5. Al terminar, evitar cargos
agentcore destroy
```

## Ajustes de producción
- **Checkpointer**: reemplazar `SqliteSaver` por AgentCore Memory o `PostgresSaver` (Aurora Serverless v2). En el
  contenedor, `/tmp` no es persistente.
- **Registro**: migrar `salida/myd.db` a Aurora con row-level security por `tenant_id`.
- **Entrada web**: CloudFront + S3 (panel) → API Gateway + Cognito → Lambda → `invoke_agent_runtime`.
- **Herramientas externas**: registrar el servidor MCP (`myd.mcp_server`) en AgentCore Gateway.
- **Logs**: CloudWatch → `/aws/bedrock-agentcore/runtimes/{agent-id}-DEFAULT`.

## Problemas frecuentes
| Síntoma | Solución |
| --- | --- |
| Model access denied | Habilitar el modelo en Bedrock en la misma región |
| Memoria no lista | Esperar 2-5 min con `agentcore status` |
| Region mismatch | Usar la misma región en `configure -r` y en el modelo |
| Permission denied | Revisar credenciales y políticas IAM del llamador |
