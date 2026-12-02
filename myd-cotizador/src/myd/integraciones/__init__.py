"""Integraciones con el mundo real: correo (Gmail) y calendario (Google Calendar).

Cada integración tiene dos implementaciones con la misma interfaz:
- "simulado": no sale a la red; deja los correos y eventos en salida/<tenant>/ (pruebas, demo, CI).
- "gmail" / "google": usa las APIs de Google con OAuth (credenciales fuera del código, ver docs/INTEGRACIONES.md).

Se eligen con MYD_CORREO y MYD_CALENDARIO en .env. El grafo nunca sabe cuál está activa.
"""
from .calendario import get_calendario
from .correo import MensajeEntrante, get_correo

__all__ = ["MensajeEntrante", "get_correo", "get_calendario"]
