# Imagen para AgentCore Runtime: linux/arm64, Python 3.12, puerto 8080 (S12).
# Construir desde la raíz del proyecto:  docker build -f deploy/agentcore/Dockerfile -t myd-cotizador .
FROM --platform=linux/arm64 python:3.12-slim
WORKDIR /app
COPY requirements.txt deploy/agentcore/requirements-deploy.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-deploy.txt
COPY src/ ./src/
COPY decision/ ./decision/
COPY data/condiciones.json ./data/
COPY data/semilla ./data/semilla
COPY deploy/agentcore/app/ ./app/
ENV MYD_SALIDA=/tmp/salida PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "app.main"]
