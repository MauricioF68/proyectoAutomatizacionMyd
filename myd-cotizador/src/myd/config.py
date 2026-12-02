"""Configuración central del cotizador. Todo valor configurable sale de variables de entorno (.env)."""
from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

try:  # las claves y modos viven en .env (nunca en el código ni en git)
    from dotenv import load_dotenv
    load_dotenv(RAIZ / ".env", override=False)
except ImportError:
    pass
DATA = RAIZ / "data"
SALIDA = Path(os.getenv("MYD_SALIDA", RAIZ / "salida"))

# Modelo de lenguaje: "local" = extractor determinista sin red (pruebas, demo sin clave).
# Ejemplos reales: "google_genai:gemini-2.5-flash", "anthropic:claude-sonnet-4-6".
MODELO = os.getenv("MYD_MODELO", "local")
MODELOS_RESPALDO = [m.strip() for m in os.getenv("MYD_MODELOS_RESPALDO", "").split(",") if m.strip()]

TENANT_POR_DEFECTO = os.getenv("MYD_TENANT", "myd-guadalupe")

# Frenos operativos (S5, S9, S11): viven en el código, no en el prompt.
MAX_INTENTOS_REVISION = 3      # ciclos de ajuste antes de escalar
RECURSION_LIMIT = 25           # tope de pasos del grafo
TESTIGO_MINUTOS = 30           # vigencia del testigo de confirmación (MCP, dos pasos)


def db_path() -> Path:
    SALIDA.mkdir(parents=True, exist_ok=True)
    return SALIDA / "myd.db"


def checkpoints_path() -> Path:
    SALIDA.mkdir(parents=True, exist_ok=True)
    return SALIDA / "checkpoints.db"
