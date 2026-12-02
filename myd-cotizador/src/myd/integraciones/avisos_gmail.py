"""Aviso inmediato de Gmail (push) con Google Cloud Pub/Sub, en modo "pull".

Gmail publica un aviso en un tema de Pub/Sub cada vez que cambia la bandeja (users.watch). Este proceso
escucha la suscripción y procesa los correos nuevos en segundos. El modo pull no necesita una URL pública,
así que funciona en la PC del equipo. En AWS se puede usar el modo push hacia el endpoint del agente.

- El watch vence a los 7 días: se renueva al iniciar y cada 24 h.
- Revisión de respaldo cada 15 min por si se pierde un aviso (la idempotencia evita duplicados).
"""
from __future__ import annotations

import logging
import os
import threading
import time

log = logging.getLogger("myd.avisos")


def tema() -> str:
    return f"projects/{os.environ['MYD_GCP_PROYECTO']}/topics/{os.getenv('MYD_PUBSUB_TEMA', 'myd-gmail')}"


def activar_watch(gmail_svc) -> dict:
    r = gmail_svc.users().watch(userId="me", body={"topicName": tema(), "labelIds": ["INBOX"],
                                                   "labelFilterBehavior": "INCLUDE"}).execute()
    log.info("Watch de Gmail activo hasta %s (historyId %s)", r.get("expiration"), r.get("historyId"))
    return r


def escuchar(procesar, gmail_svc, credenciales, respaldo_min: int = 15, renovar_h: int = 24) -> None:
    """Bloquea: llama a procesar() con cada aviso, cada `respaldo_min` minutos y renueva el watch."""
    from google.cloud import pubsub_v1

    candado = threading.Lock()

    def ejecutar(origen: str) -> None:
        with candado:                       # un solo procesamiento a la vez
            try:
                hechos = procesar()
                if hechos:
                    log.info("%s: %d correo(s) procesado(s)", origen, len(hechos))
            except Exception:  # noqa: BLE001
                log.exception("Error procesando la bandeja (%s)", origen)

    def al_recibir(mensaje) -> None:
        mensaje.ack()
        ejecutar("aviso")

    def respaldo() -> None:
        ultimo_watch = time.time()
        while True:
            time.sleep(respaldo_min * 60)
            ejecutar("revisión de respaldo")
            if time.time() - ultimo_watch > renovar_h * 3600:
                activar_watch(gmail_svc)
                ultimo_watch = time.time()

    activar_watch(gmail_svc)
    ejecutar("inicio")
    threading.Thread(target=respaldo, daemon=True).start()
    sub = pubsub_v1.SubscriberClient(credentials=credenciales)
    ruta = sub.subscription_path(os.environ["MYD_GCP_PROYECTO"], os.getenv("MYD_PUBSUB_SUSCRIPCION", "myd-gmail-sub"))
    log.info("Escuchando avisos en %s", ruta)
    with sub:
        sub.subscribe(ruta, callback=al_recibir).result()
