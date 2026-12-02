"""Registro transaccional (SQLite): cotizaciones, correlativos, eventos de auditoría y testigos.

- Toda consulta filtra por tenant_id: ningún tenant ve datos de otro (S12).
- El correlativo se guarda y se incrementa dentro de una transacción (sin números repetidos).
- Cada cambio de estado deja un evento en la tabla eventos (invariante 8: trazabilidad).
- Las transiciones de estado están cerradas: lo irreversible no se repite (idempotencia, S10).
"""
from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Iterator

from . import config

TRANSICIONES = {
    "borrador": {"enviada", "rechazada", "escalada", "borrador"},
    "enviada": {"aceptada", "vencida"},
    "aceptada": {"agendada"},
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cotizaciones (
  tenant_id TEXT NOT NULL, numero TEXT NOT NULL, empresa TEXT, ruc TEXT, clave TEXT,
  estado TEXT NOT NULL, decision TEXT, motivo TEXT, thread_id TEXT, datos TEXT NOT NULL,
  fecha TEXT NOT NULL, actualizado TEXT NOT NULL, PRIMARY KEY (tenant_id, numero));
CREATE TABLE IF NOT EXISTS correlativos (tenant_id TEXT NOT NULL, serie TEXT NOT NULL, ultimo INTEGER NOT NULL,
  PRIMARY KEY (tenant_id, serie));
CREATE TABLE IF NOT EXISTS eventos (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT NOT NULL, numero TEXT,
  evento TEXT NOT NULL, actor TEXT NOT NULL, detalle TEXT, fecha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS testigos (testigo TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, numero TEXT NOT NULL,
  accion TEXT NOT NULL, vence TEXT NOT NULL, usado INTEGER NOT NULL DEFAULT 0);
"""


@contextmanager
def conexion() -> Iterator[sqlite3.Connection]:
    cx = sqlite3.connect(config.db_path(), timeout=10)
    cx.row_factory = sqlite3.Row
    try:
        cx.executescript(ESQUEMA)
        yield cx
        cx.commit()
    except Exception:
        cx.rollback()
        raise
    finally:
        cx.close()


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def registrar_evento(tenant_id: str, numero: str | None, evento: str, actor: str = "sistema", **detalle: Any) -> None:
    with conexion() as cx:
        cx.execute("INSERT INTO eventos (tenant_id, numero, evento, actor, detalle, fecha) VALUES (?,?,?,?,?,?)",
                   (tenant_id, numero, evento, actor, json.dumps(detalle, ensure_ascii=False, default=str), _ahora()))


def siguiente_numero(tenant_id: str, cond: dict) -> str:
    """Reserva el siguiente correlativo DT-26-### de forma atómica."""
    with conexion() as cx:
        cx.execute("BEGIN IMMEDIATE")
        fila = cx.execute("SELECT ultimo FROM correlativos WHERE tenant_id=? AND serie=?", (tenant_id, cond["serie"])).fetchone()
        n = (fila["ultimo"] + 1) if fila else cond["correlativo_inicial"]
        cx.execute("INSERT INTO correlativos (tenant_id, serie, ultimo) VALUES (?,?,?) "
                   "ON CONFLICT(tenant_id, serie) DO UPDATE SET ultimo=excluded.ultimo", (tenant_id, cond["serie"], n))
    return f"{cond['serie']}-{n:03d}"


def clave(ruc: str, items: list[dict]) -> str:
    return ruc + "|" + ",".join(sorted(f"{i['equipo']}-{i.get('potencia')}-{i['servicio']}-x{i.get('cantidad', 1)}" for i in items))


def duplicado(tenant_id: str, ruc: str, items: list[dict]) -> str | None:
    with conexion() as cx:
        fila = cx.execute("SELECT numero FROM cotizaciones WHERE tenant_id=? AND clave=? AND estado IN ('borrador','enviada')",
                          (tenant_id, clave(ruc, items))).fetchone()
    return fila["numero"] if fila else None


def guardar(tenant_id: str, numero: str, datos: dict, estado: str = "borrador", **campos: Any) -> None:
    with conexion() as cx:
        cx.execute("INSERT OR REPLACE INTO cotizaciones (tenant_id, numero, empresa, ruc, clave, estado, decision, motivo, "
                   "thread_id, datos, fecha, actualizado) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (tenant_id, numero, datos.get("empresa"), datos.get("ruc"), datos.get("clave"), estado,
                    campos.get("decision"), campos.get("motivo"), campos.get("thread_id"),
                    json.dumps(datos, ensure_ascii=False, default=str), date.today().isoformat(), _ahora()))
    registrar_evento(tenant_id, numero, f"cotizacion_{estado}", decision=campos.get("decision"), motivo=campos.get("motivo"))


def _a_dict(f: sqlite3.Row) -> dict:
    d = json.loads(f["datos"])
    d.update(numero=f["numero"], tenant_id=f["tenant_id"], estado=f["estado"], decision=f["decision"],
             motivo=f["motivo"], thread_id=f["thread_id"], fecha=f["fecha"], actualizado=f["actualizado"])
    return d


def obtener(tenant_id: str, numero: str) -> dict | None:
    with conexion() as cx:
        f = cx.execute("SELECT * FROM cotizaciones WHERE tenant_id=? AND numero=?", (tenant_id, numero)).fetchone()
    return _a_dict(f) if f else None


def listar(tenant_id: str, estado: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM cotizaciones WHERE tenant_id=?", [tenant_id]
    if estado:
        q += " AND estado=?"
        args.append(estado)
    with conexion() as cx:
        return [_a_dict(f) for f in cx.execute(q + " ORDER BY numero DESC", args).fetchall()]


def eventos(tenant_id: str, numero: str | None = None, limite: int = 200) -> list[dict]:
    q, args = "SELECT * FROM eventos WHERE tenant_id=?", [tenant_id]
    if numero:
        q += " AND numero=?"
        args.append(numero)
    with conexion() as cx:
        filas = cx.execute(q + " ORDER BY id DESC LIMIT ?", [*args, limite]).fetchall()
    return [dict(f) | {"detalle": json.loads(f["detalle"] or "{}")} for f in filas]


def cambiar_estado(tenant_id: str, numero: str, nuevo: str, actor: str = "sistema", **extra: Any) -> dict:
    """Aplica una transición permitida. Lanza ValueError si no lo es (evita dobles envíos)."""
    with conexion() as cx:
        f = cx.execute("SELECT * FROM cotizaciones WHERE tenant_id=? AND numero=?", (tenant_id, numero)).fetchone()
        if f is None:
            raise ValueError(f"No existe la cotización {numero}")
        if nuevo not in TRANSICIONES.get(f["estado"], set()):
            raise ValueError(f"Transición no permitida: {f['estado']} -> {nuevo}")
        datos = json.loads(f["datos"]) | extra
        cx.execute("UPDATE cotizaciones SET estado=?, datos=?, actualizado=? WHERE tenant_id=? AND numero=?",
                   (nuevo, json.dumps(datos, ensure_ascii=False, default=str), _ahora(), tenant_id, numero))
    registrar_evento(tenant_id, numero, f"estado_{nuevo}", actor=actor, **extra)
    return obtener(tenant_id, numero)  # type: ignore[return-value]


# ---- Testigos de un solo uso (confirmación en dos pasos, S5) --------------------------------

def emitir_testigo(tenant_id: str, numero: str, accion: str) -> str:
    t = secrets.token_urlsafe(16)
    vence = (datetime.now() + timedelta(minutes=config.TESTIGO_MINUTOS)).isoformat(timespec="seconds")
    with conexion() as cx:
        cx.execute("INSERT INTO testigos (testigo, tenant_id, numero, accion, vence) VALUES (?,?,?,?,?)",
                   (t, tenant_id, numero, accion, vence))
    registrar_evento(tenant_id, numero, "testigo_emitido", accion=accion)
    return t


def consumir_testigo(tenant_id: str, testigo: str, accion: str) -> str:
    """Devuelve el número de cotización del testigo y lo marca como usado. Un testigo vale una sola vez."""
    with conexion() as cx:
        cx.execute("BEGIN IMMEDIATE")
        f = cx.execute("SELECT * FROM testigos WHERE testigo=?", (testigo,)).fetchone()
        if f is None or f["tenant_id"] != tenant_id or f["accion"] != accion:
            raise ValueError("Testigo inválido para esta acción")
        if f["usado"]:
            raise ValueError("Testigo ya consumido: la acción ya se ejecutó")
        if f["vence"] < _ahora():
            raise ValueError("Testigo vencido")
        cx.execute("UPDATE testigos SET usado=1 WHERE testigo=?", (testigo,))
    return f["numero"]
