"""Base de datos de cotización: equipos, rangos de potencia, servicios, tarifas, repuestos, zonas,
recargos, descuentos, reglas, clientes y técnicos. Todo por tenant (S12).

- La semilla vive en data/semilla/catalogo_myd.json (versionada, revisable en un diff).
- Si un tenant no tiene catálogo, se siembra solo la primera vez que se usa.
- Los precios SOLO cambian con actualizar_tarifa(): queda en historial_precios quién, cuándo y por qué.
  El modelo de lenguaje lee el catálogo, nunca lo escribe (invariante 2).
"""
from __future__ import annotations

import json
import re
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from . import config, registro

SEMILLA = config.DATA / "semilla" / "catalogo_myd.json"
HP_A_KW = Decimal("0.7457")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cat_reglas (tenant_id TEXT, clave TEXT, valor TEXT, PRIMARY KEY (tenant_id, clave));
CREATE TABLE IF NOT EXISTS cat_equipos (tenant_id TEXT, codigo TEXT, nombre TEXT, usa_potencia INTEGER, PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS cat_rangos (tenant_id TEXT, equipo TEXT, codigo TEXT, desde_kw REAL, hasta_kw REAL,
  PRIMARY KEY (tenant_id, equipo, codigo));
CREATE TABLE IF NOT EXISTS cat_servicios (tenant_id TEXT, codigo TEXT, nombre TEXT, PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS cat_tarifas (tenant_id TEXT, id TEXT, equipo TEXT, servicio TEXT, rango TEXT, nombre TEXT,
  precio TEXT, costo TEXT, horas REAL, incluye TEXT, requiere_revision INTEGER, activo INTEGER DEFAULT 1,
  PRIMARY KEY (tenant_id, id));
CREATE TABLE IF NOT EXISTS cat_repuestos (tenant_id TEXT, codigo TEXT, nombre TEXT, equipo TEXT, precio TEXT, costo TEXT,
  PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS cat_zonas (tenant_id TEXT, ciudad TEXT, provincia TEXT, distancia_km REAL, traslado_usd TEXT,
  cobertura INTEGER, PRIMARY KEY (tenant_id, ciudad));
CREATE TABLE IF NOT EXISTS cat_recargos (tenant_id TEXT, codigo TEXT, nombre TEXT, porcentaje TEXT, palabras TEXT,
  PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS cat_descuentos (tenant_id TEXT, codigo TEXT, nombre TEXT, porcentaje TEXT, min_unidades INTEGER,
  max_unidades INTEGER, condicion TEXT, PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS clientes (tenant_id TEXT, ruc TEXT, razon_social TEXT, correos TEXT, ciudad TEXT, segmento TEXT,
  aceptadas INTEGER DEFAULT 0, PRIMARY KEY (tenant_id, ruc));
CREATE TABLE IF NOT EXISTS tecnicos (tenant_id TEXT, codigo TEXT, nombre TEXT, correo TEXT, zona TEXT, especialidades TEXT,
  activo INTEGER DEFAULT 1, PRIMARY KEY (tenant_id, codigo));
CREATE TABLE IF NOT EXISTS historial_precios (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT, tarifa_id TEXT,
  anterior TEXT, nuevo TEXT, actor TEXT, motivo TEXT, fecha TEXT);
"""

TABLAS = ("cat_reglas", "cat_equipos", "cat_rangos", "cat_servicios", "cat_tarifas", "cat_repuestos", "cat_zonas",
          "cat_recargos", "cat_descuentos", "clientes", "tecnicos")


@contextmanager
def conexion() -> Iterator[Any]:
    with registro.conexion() as cx:
        cx.executescript(ESQUEMA)
        yield cx


def sembrar(tenant_id: str, ruta: Path | None = None, reemplazar: bool = False) -> int:
    """Carga la semilla para un tenant. Devuelve el número de tarifas cargadas."""
    s = json.loads(Path(ruta or SEMILLA).read_text(encoding="utf-8"))
    with conexion() as cx:
        if reemplazar:
            for t in TABLAS:
                cx.execute(f"DELETE FROM {t} WHERE tenant_id=?", (tenant_id,))
        ins = "INSERT OR REPLACE INTO "
        cx.executemany(ins + "cat_reglas VALUES (?,?,?)", [(tenant_id, k, str(v)) for k, v in s["reglas"].items()])
        cx.executemany(ins + "cat_equipos VALUES (?,?,?,?)",
                       [(tenant_id, e["codigo"], e["nombre"], int(e["usa_potencia"])) for e in s["equipos"]])
        cx.executemany(ins + "cat_rangos VALUES (?,?,?,?,?)",
                       [(tenant_id, r["equipo"], r["codigo"], r["desde_kw"], r["hasta_kw"]) for r in s["rangos"]])
        cx.executemany(ins + "cat_servicios VALUES (?,?,?)", [(tenant_id, v["codigo"], v["nombre"]) for v in s["servicios"]])
        cx.executemany(ins + "cat_tarifas VALUES (?,?,?,?,?,?,?,?,?,?,?,1)",
                       [(tenant_id, t["id"], t["equipo"], t["servicio"], t["rango"], t["nombre"], str(t["precio"]),
                         str(t["costo"]), t["horas"], json.dumps(t["incluye"], ensure_ascii=False), int(t["requiere_revision"]))
                        for t in s["tarifas"]])
        cx.executemany(ins + "cat_repuestos VALUES (?,?,?,?,?,?)",
                       [(tenant_id, r["codigo"], r["nombre"], r["equipo"], str(r["precio"]), str(r["costo"])) for r in s["repuestos"]])
        cx.executemany(ins + "cat_zonas VALUES (?,?,?,?,?,?)",
                       [(tenant_id, z["ciudad"], z["provincia"], z["distancia_km"], str(z["traslado_usd"]), int(z["cobertura"]))
                        for z in s["zonas"]])
        cx.executemany(ins + "cat_recargos VALUES (?,?,?,?,?)",
                       [(tenant_id, r["codigo"], r["nombre"], r["porcentaje"], json.dumps(r["palabras"], ensure_ascii=False))
                        for r in s["recargos"]])
        cx.executemany(ins + "cat_descuentos VALUES (?,?,?,?,?,?,?)",
                       [(tenant_id, d["codigo"], d["nombre"], d["porcentaje"], d["min_unidades"], d["max_unidades"], d["condicion"])
                        for d in s["descuentos"]])
        cx.executemany(ins + "clientes VALUES (?,?,?,?,?,?,?)",
                       [(tenant_id, c["ruc"], c["razon_social"], json.dumps(c["correos"]), c["ciudad"], c["segmento"], c["aceptadas"])
                        for c in s["clientes"]])
        cx.executemany(ins + "tecnicos VALUES (?,?,?,?,?,?,1)",
                       [(tenant_id, t["codigo"], t["nombre"], t["correo"], t["zona"], json.dumps(t["especialidades"]))
                        for t in s["tecnicos"]])
    registro.registrar_evento(tenant_id, None, "catalogo_sembrado", tarifas=len(s["tarifas"]))
    return len(s["tarifas"])



def asegurar(tenant_id: str) -> None:
    """Siembra el catálogo de un tenant la primera vez que se usa."""
    with conexion() as cx:
        vacio = cx.execute("SELECT 1 FROM cat_tarifas WHERE tenant_id=? LIMIT 1", (tenant_id,)).fetchone() is None
    if vacio:
        sembrar(tenant_id)


def cargar(tenant_id: str | None = None) -> dict:
    """Catálogo completo de un tenant como diccionario (lo usan el motor de precios, el MCP y la interfaz)."""
    t = tenant_id or config.TENANT_POR_DEFECTO
    asegurar(t)
    with conexion() as cx:
        q = lambda sql: [dict(f) for f in cx.execute(sql, (t,)).fetchall()]  # noqa: E731
        reglas = {f["clave"]: f["valor"] for f in q("SELECT clave, valor FROM cat_reglas WHERE tenant_id=?")}
        tarifas = q("SELECT * FROM cat_tarifas WHERE tenant_id=? AND activo=1 ORDER BY equipo, servicio, rango")
        cat = {
            "moneda": reglas.get("moneda", "USD"), "igv": float(reglas.get("igv", "0.18")), "reglas": reglas,
            "equipos": q("SELECT codigo, nombre, usa_potencia FROM cat_equipos WHERE tenant_id=?"),
            "rangos": q("SELECT equipo, codigo, desde_kw, hasta_kw FROM cat_rangos WHERE tenant_id=? ORDER BY equipo, desde_kw"),
            "servicios": q("SELECT codigo, nombre FROM cat_servicios WHERE tenant_id=?"),
            "paquetes": [{"id": x["id"], "nombre": x["nombre"], "equipo": x["equipo"], "servicio": x["servicio"],
                          "rango": x["rango"], "precio_lista": float(Decimal(x["precio"])), "costo": float(Decimal(x["costo"])),
                          "horas": x["horas"], "incluye": json.loads(x["incluye"]), "requiere_revision": bool(x["requiere_revision"])}
                         for x in tarifas],
            "repuestos": q("SELECT codigo, nombre, equipo, precio, costo FROM cat_repuestos WHERE tenant_id=?"),
            "zonas": q("SELECT ciudad, provincia, distancia_km, traslado_usd, cobertura FROM cat_zonas WHERE tenant_id=?"),
            "recargos": [dict(r, palabras=json.loads(r["palabras"]))
                         for r in q("SELECT codigo, nombre, porcentaje, palabras FROM cat_recargos WHERE tenant_id=?")],
            "descuentos": q("SELECT codigo, nombre, porcentaje, min_unidades, max_unidades, condicion FROM cat_descuentos WHERE tenant_id=?"),
        }
    return cat


# ------------------------------- búsquedas -----------------------------------------------

def potencia_kw(potencia: str | None) -> Decimal | None:
    """'45kw' -> 45; '150hp' -> 111.86. None si no se puede leer."""
    if not potencia:
        return None
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)(kw|hp)", potencia.lower().replace(" ", ""))
    if not m:
        return None
    v = Decimal(m.group(1).replace(",", "."))
    return (v * HP_A_KW).quantize(Decimal("0.01")) if m.group(2) == "hp" else v


def rango_de(equipo: str, potencia: str | None, cat: dict) -> str | None:
    kw = potencia_kw(potencia)
    if kw is None:
        return None
    for r in cat["rangos"]:
        if r["equipo"] == equipo and Decimal(str(r["desde_kw"])) < kw <= Decimal(str(r["hasta_kw"])):
            return r["codigo"]
    return None


def zona(ciudad: str | None, cat: dict) -> dict | None:
    if not ciudad:
        return None
    c = ciudad.strip().lower()
    return next((z for z in cat["zonas"] if z["ciudad"] == c), None)


def cliente(tenant_id: str, ruc: str | None) -> dict | None:
    if not ruc:
        return None
    asegurar(tenant_id)
    with conexion() as cx:
        f = cx.execute("SELECT * FROM clientes WHERE tenant_id=? AND ruc=?", (tenant_id, ruc)).fetchone()
    return dict(f, correos=json.loads(f["correos"])) if f else None


def cliente_por_correo(tenant_id: str, correo: str) -> dict | None:
    asegurar(tenant_id)
    with conexion() as cx:
        filas = cx.execute("SELECT * FROM clientes WHERE tenant_id=?", (tenant_id,)).fetchall()
    for f in filas:
        if correo.lower() in [c.lower() for c in json.loads(f["correos"])]:
            return dict(f, correos=json.loads(f["correos"]))
    return None


def sumar_aceptada(tenant_id: str, ruc: str, empresa: str, correo: str | None = None) -> None:
    """Al aceptar una cotización, el cliente suma historial (base del descuento por cliente frecuente)."""
    with conexion() as cx:
        f = cx.execute("SELECT correos FROM clientes WHERE tenant_id=? AND ruc=?", (tenant_id, ruc)).fetchone()
        if f:
            correos = json.loads(f["correos"])
            if correo and correo not in correos:
                correos.append(correo)
            cx.execute("UPDATE clientes SET aceptadas = aceptadas + 1, correos=? WHERE tenant_id=? AND ruc=?",
                       (json.dumps(correos), tenant_id, ruc))
        else:
            cx.execute("INSERT INTO clientes VALUES (?,?,?,?,?,?,1)",
                       (tenant_id, ruc, empresa, json.dumps([correo] if correo else []), None, None))


def tecnicos(tenant_id: str, especialidad: str | None = None) -> list[dict]:
    asegurar(tenant_id)
    with conexion() as cx:
        filas = [dict(f, especialidades=json.loads(f["especialidades"]))
                 for f in cx.execute("SELECT * FROM tecnicos WHERE tenant_id=? AND activo=1 ORDER BY codigo", (tenant_id,))]
    return [f for f in filas if especialidad is None or especialidad in f["especialidades"]]


# ------------------------------- administración (solo humanos) -----------------------------

def actualizar_tarifa(tenant_id: str, tarifa_id: str, precio: Decimal | str, actor: str, motivo: str,
                      costo: Decimal | str | None = None) -> dict:
    precio = Decimal(str(precio))
    if precio <= 0:
        raise ValueError("El precio debe ser mayor que cero")
    if len(motivo.strip()) < 5:
        raise ValueError("Indica el motivo del cambio de precio")
    asegurar(tenant_id)
    with conexion() as cx:
        f = cx.execute("SELECT precio, costo FROM cat_tarifas WHERE tenant_id=? AND id=?", (tenant_id, tarifa_id)).fetchone()
        if f is None:
            raise ValueError(f"No existe la tarifa {tarifa_id}")
        nuevo_costo = str(Decimal(str(costo))) if costo is not None else f["costo"]
        cx.execute("UPDATE cat_tarifas SET precio=?, costo=? WHERE tenant_id=? AND id=?",
                   (f"{precio:.2f}", nuevo_costo, tenant_id, tarifa_id))
        cx.execute("INSERT INTO historial_precios (tenant_id, tarifa_id, anterior, nuevo, actor, motivo, fecha) VALUES (?,?,?,?,?,?,?)",
                   (tenant_id, tarifa_id, f["precio"], f"{precio:.2f}", actor, motivo, datetime.now().isoformat(timespec="seconds")))
    registro.registrar_evento(tenant_id, None, "tarifa_actualizada", actor=actor, tarifa=tarifa_id,
                              anterior=f["precio"], nuevo=f"{precio:.2f}", motivo=motivo)
    return {"id": tarifa_id, "anterior": f["precio"], "nuevo": f"{precio:.2f}"}


def historial(tenant_id: str, tarifa_id: str | None = None) -> list[dict]:
    q, a = "SELECT * FROM historial_precios WHERE tenant_id=?", [tenant_id]
    if tarifa_id:
        q += " AND tarifa_id=?"
        a.append(tarifa_id)
    with conexion() as cx:
        return [dict(f) for f in cx.execute(q + " ORDER BY id DESC", a).fetchall()]
