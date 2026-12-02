"""Autoriza una sola vez la cuenta de Google (Gmail, Calendar, Pub/Sub). Abre el navegador.

Requisito: secretos/credentials.json (cliente OAuth "App de escritorio"). Crea secretos/token.json.
Uso: python scripts/autorizar_google.py
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

from myd.integraciones.google_auth import credenciales, ruta_token, servicio  # noqa: E402

credenciales(interactivo=True)
perfil = servicio("gmail", "v1").users().getProfile(userId="me").execute()
print(f"Autorizado: {perfil['emailAddress']} ({perfil.get('messagesTotal', '?')} correos). Token en {ruta_token()}")
