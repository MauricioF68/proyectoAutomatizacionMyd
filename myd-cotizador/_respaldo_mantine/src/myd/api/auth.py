"""Usuarios, contraseñas y tokens de la API.

- Contraseñas: hash PBKDF2-SHA256 con sal aleatoria; nunca se guardan ni se registran en texto plano.
- Token: JWT firmado con MYD_API_SECRETO (.env, invariante 12). Lleva usuario, rol y tenant_id; el tenant
  de cada petición sale de aquí y no del cuerpo de la petición (invariante 11).
- Roles jerárquicos: vendedor < aprobador < admin.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from .. import registro

ROLES = {"vendedor": 1, "aprobador": 2, "admin": 3}
ITERACIONES = 310_000
HORAS_TOKEN = 10

ESQUEMA = """CREATE TABLE IF NOT EXISTS usuarios (usuario TEXT PRIMARY KEY, nombre TEXT NOT NULL, tenant_id TEXT NOT NULL,
  rol TEXT NOT NULL, sal TEXT NOT NULL, hash TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1, creado TEXT NOT NULL)"""


def _secreto() -> str:
    s = os.getenv("MYD_API_SECRETO")
    if not s:
        raise RuntimeError("Falta MYD_API_SECRETO en el entorno (.env). Genera uno con: python -c \"import secrets;print(secrets.token_urlsafe(48))\"")
    return s


def _hash(clave: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), ITERACIONES).hex()


def crear_usuario(usuario: str, clave: str, rol: str, tenant_id: str, nombre: str | None = None) -> None:
    if rol not in ROLES:
        raise ValueError(f"Rol inválido: {rol}. Usa uno de {list(ROLES)}")
    if len(clave) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres")
    sal = secrets.token_hex(16)
    with registro.conexion() as cx:
        cx.execute(ESQUEMA)
        cx.execute("INSERT INTO usuarios (usuario, nombre, tenant_id, rol, sal, hash, creado) VALUES (?,?,?,?,?,?,datetime('now'))",
                   (usuario, nombre or usuario, tenant_id, rol, sal, _hash(clave, sal)))
    registro.registrar_evento(tenant_id, None, "usuario_creado", actor="admin", usuario=usuario, rol=rol)


def verificar(usuario: str, clave: str) -> dict | None:
    """Devuelve el usuario si la contraseña es correcta; None en cualquier otro caso (sin decir cuál falló)."""
    with registro.conexion() as cx:
        cx.execute(ESQUEMA)
        f = cx.execute("SELECT * FROM usuarios WHERE usuario=? AND activo=1", (usuario,)).fetchone()
    if f is None or not hmac.compare_digest(_hash(clave, f["sal"]), f["hash"]):
        return None
    return {"usuario": f["usuario"], "nombre": f["nombre"], "rol": f["rol"], "tenant_id": f["tenant_id"]}


def emitir_token(u: dict) -> str:
    ahora = datetime.now(timezone.utc)
    datos = {"sub": u["usuario"], "nombre": u["nombre"], "rol": u["rol"], "tenant_id": u["tenant_id"],
             "iat": ahora, "exp": ahora + timedelta(hours=HORAS_TOKEN)}
    return jwt.encode(datos, _secreto(), algorithm="HS256")


def leer_token(token: str) -> dict:
    """Valida firma y vencimiento. Lanza jwt.PyJWTError si el token no es válido."""
    d = jwt.decode(token, _secreto(), algorithms=["HS256"])
    return {"usuario": d["sub"], "nombre": d["nombre"], "rol": d["rol"], "tenant_id": d["tenant_id"]}


def tiene_rol(u: dict, minimo: str) -> bool:
    return ROLES.get(u["rol"], 0) >= ROLES[minimo]
