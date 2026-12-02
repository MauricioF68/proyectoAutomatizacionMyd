# 03 · Plan de trabajo

El plan completo, con diagrama y riesgos, está en el documento compartido:
[Plan de implementación: MYD Cotizador real](https://claude.ai/artifact/XD8FCc8a85xgH1VoS7hbQV) (aprobado el 30/11/2026).

Decisiones tomadas en la revisión con Mauricio:
- Gmail como correo; lectura inmediata por aviso (Pub/Sub) en lugar de cada 2 minutos, con revisión de respaldo cada 15 min.
- Lo no relacionado se etiqueta, no se manda a Spam; se agrega la salida "dudoso" para revisión humana.
- Backend en Python; interfaz React + API FastAPI (Laravel descartado: no tiene LangGraph ni MCP y duplicaría reglas).
- Aprobación humana siempre antes de enviar (recomendado; pendiente de confirmación en la tarjeta de decisión).
