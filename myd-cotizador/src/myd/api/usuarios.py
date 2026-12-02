"""Usuarios, roles y sesiones (JWT). Las claves se guardan con PBKDF2 (nunca en texto plano)."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone

import jwt

from .. import config, registro

ROLES = {"vendedor": 1, "aprobador": 2, "administrador": 3}
ESQUEMA = """CREATE TABLE IF NOT EXISTS usuarios (tenant_id TEXT NOT NULL, usuario TEXT NOT NULL, nombre TEXT, rol TEXT NOT NULL,
  clave TEXT NOT NULL, activo INTEGER DEFAULT 1, creado TEXT, PRIMARY KEY (tenant_id, usuario));"""
_secreto_temporal = secrets.token_urlsafe(48)


def secreto() -> str:
    s = os.getenv("MYD_JWT_SECRETO")
    if not s:
        print("AVISO: MYD_JWT_SECRETO vacío; las sesiones se pierden al reiniciar la API.", file=sys.stderr)
        return _secreto_temporal
    return s


def _hash(clave: str, sal: bytes | None = None) -> str:
    sal = sal or secrets.token_bytes(16)
    return sal.hex() + "$" + hashlib.pbkdf2_hmac("sha256", clave.encode(), sal, 200_000).hex()


def _verificar(clave: str, guardado: str) -> bool:
    sal, _ = guardado.split("$", 1)
    return hmac.compare_digest(_hash(clave, bytes.fromhex(sal)), guardado)


def crear(tenant_id: str, usuario: str, rol: str, clave: str, nombre: str = "") -> None:
    if rol not in ROLES:
        raise ValueError(f"Rol no válido: {rol}")
    if len(clave) < 8:
        raise ValueError("La clave debe tener al menos 8 caracteres")
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        cx.execute("INSERT OR REPLACE INTO usuarios VALUES (?,?,?,?,?,1,?)",
                   (tenant_id, usuario, nombre or usuario, rol, _hash(clave), datetime.now().isoformat(timespec="seconds")))
    registro.registrar_evento(tenant_id, None, "usuario_creado", usuario=usuario, rol=rol)


def asegurar_iniciales(tenant_id: str | None = None) -> None:
    t = tenant_id or config.TENANT_POR_DEFECTO
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        hay = cx.execute("SELECT 1 FROM usuarios WHERE tenant_id=? LIMIT 1", (t,)).fetchone()
    if hay:
        return
    for parte in filter(None, os.getenv("MYD_USUARIOS_INICIALES", "").split(",")):
        u, rol, clave = parte.strip().split(":", 2)
        crear(t, u, rol, clave)


def autenticar(usuario: str, clave: str, tenant_id: str | None = None) -> dict | None:
    t = tenant_id or config.TENANT_POR_DEFECTO
    asegurar_iniciales(t)
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        f = cx.execute("SELECT * FROM usuarios WHERE tenant_id=? AND usuario=? AND activo=1", (t, usuario)).fetchone()
    if f is None or not _verificar(clave, f["clave"]):
        registro.registrar_evento(t, None, "login_fallido", usuario=usuario)
        return None
    return {"usuario": f["usuario"], "nombre": f["nombre"], "rol": f["rol"], "tenant_id": t}


def emitir_token(u: dict, horas: int = 10) -> str:
    return jwt.encode({**u, "exp": datetime.now(timezone.utc) + timedelta(hours=horas)}, secreto(), algorithm="HS256")


def leer_token(token: str) -> dict:
    return jwt.decode(token, secreto(), algorithms=["HS256"])


def listar(tenant_id: str) -> list[dict]:
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        return [dict(f) for f in cx.execute("SELECT usuario, nombre, rol, activo, creado FROM usuarios WHERE tenant_id=?",
                                            (tenant_id,)).fetchall()]
