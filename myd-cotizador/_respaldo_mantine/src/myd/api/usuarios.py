"""Alta de usuarios por consola (la contraseña se pide oculta, no queda en el historial de la terminal).

Uso:  python -m myd.api.usuarios crear <usuario> --rol aprobador [--tenant myd-guadalupe] [--nombre "Ana Pérez"]
"""
from __future__ import annotations

import argparse
import getpass

from .. import config
from .auth import ROLES, crear_usuario


def main() -> None:
    p = argparse.ArgumentParser(description="Gestión de usuarios de la API MYD")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crear", help="Crear un usuario")
    c.add_argument("usuario")
    c.add_argument("--rol", choices=list(ROLES), required=True)
    c.add_argument("--tenant", default=config.TENANT_POR_DEFECTO)
    c.add_argument("--nombre")
    a = p.parse_args()
    clave = getpass.getpass("Contraseña (mín. 8 caracteres): ")
    if clave != getpass.getpass("Repite la contraseña: "):
        raise SystemExit("Las contraseñas no coinciden")
    crear_usuario(a.usuario, clave, a.rol, a.tenant, a.nombre)
    print(f"Usuario '{a.usuario}' creado con rol {a.rol} en {a.tenant}.")


if __name__ == "__main__":
    main()
