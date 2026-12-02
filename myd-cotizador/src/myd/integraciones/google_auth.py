"""Autorización OAuth 2.0 con Google (Gmail + Calendar) para una cuenta de la empresa.

- credentials.json: cliente OAuth "App de escritorio" descargado de Google Cloud Console.
- token.json: se crea la primera vez con `python scripts/autorizar_google.py` (abre el navegador).
Ambos viven en la carpeta secretos/ (ignorada por git). Nunca se copian al código ni a la imagen Docker.
"""
from __future__ import annotations

import os
from pathlib import Path

from .. import config

ALCANCES = [
    "https://www.googleapis.com/auth/gmail.modify",     # leer, etiquetar y enviar correos
    "https://www.googleapis.com/auth/calendar.events",  # crear y actualizar eventos
    "https://www.googleapis.com/auth/pubsub",           # escuchar los avisos de Gmail (Pub/Sub)
]


def ruta_credenciales() -> Path:
    return Path(os.getenv("MYD_GOOGLE_CREDENCIALES", config.RAIZ / "secretos" / "credentials.json"))


def ruta_token() -> Path:
    return Path(os.getenv("MYD_GOOGLE_TOKEN", config.RAIZ / "secretos" / "token.json"))


def credenciales(interactivo: bool = False):
    """Devuelve credenciales válidas. Si no hay token y interactivo=True, abre el navegador para autorizar."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token = ruta_token()
    cred = Credentials.from_authorized_user_file(str(token), ALCANCES) if token.exists() else None
    if cred and cred.valid:
        return cred
    if cred and cred.expired and cred.refresh_token:
        cred.refresh(Request())
    elif interactivo:
        from google_auth_oauthlib.flow import InstalledAppFlow

        origen = ruta_credenciales()
        if not origen.exists():
            raise FileNotFoundError(f"No existe {origen}. Descárgalo de Google Cloud (ver docs/INTEGRACIONES.md).")
        cred = InstalledAppFlow.from_client_secrets_file(str(origen), ALCANCES).run_local_server(port=0)
    else:
        raise RuntimeError("Google no está autorizado. Ejecuta: python scripts/autorizar_google.py")
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(cred.to_json(), encoding="utf-8")
    return cred


def servicio(api: str, version: str):
    from googleapiclient.discovery import build

    return build(api, version, credentials=credenciales(), cache_discovery=False)
