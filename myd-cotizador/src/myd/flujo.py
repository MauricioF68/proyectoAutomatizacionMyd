"""Compatibilidad con la versión 1 (panel antiguo). Usar myd.servicio en código nuevo."""
from __future__ import annotations

from pathlib import Path

from . import config, servicio


def aprobar(num: str, aprobador: str = "administrador") -> Path:
    r = servicio.revisar_cotizacion(num, {"aprobado": True, "aprobador": aprobador}, config.TENANT_POR_DEFECTO)
    return Path(r["pdf"])


def procesar_aceptacion(texto: str) -> dict:
    return servicio.procesar_aceptacion(texto, config.TENANT_POR_DEFECTO)
