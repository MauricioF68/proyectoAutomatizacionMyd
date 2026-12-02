"""Registro simple en JSON: correlativo, cotizaciones y estado (sin datos reales)."""
import json
from pathlib import Path
from datetime import date

RUTA = Path(__file__).resolve().parents[2] / "salida" / "registro.json"


def _leer() -> dict:
    return json.loads(RUTA.read_text(encoding="utf-8")) if RUTA.exists() else {"cotizaciones": {}}


def _guardar(d: dict) -> None:
    RUTA.parent.mkdir(exist_ok=True)
    RUTA.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def siguiente_numero(cond: dict) -> str:
    n = cond["correlativo_inicial"] + len(_leer()["cotizaciones"])
    return f"{cond['serie']}-{n:03d}"


def clave(ruc: str, items: list[dict]) -> str:
    return ruc + "|" + ",".join(sorted(f"{i['equipo']}-{i.get('potencia')}-{i['servicio']}" for i in items))


def duplicado(ruc: str, items: list[dict]) -> str | None:
    for num, c in _leer()["cotizaciones"].items():
        if c["clave"] == clave(ruc, items) and c["estado"] in ("borrador", "aprobada", "enviada"):
            return num
    return None


def guardar(num: str, datos: dict) -> None:
    d = _leer(); d["cotizaciones"][num] = {**datos, "fecha": date.today().isoformat()}; _guardar(d)


def obtener(num: str) -> dict | None:
    return _leer()["cotizaciones"].get(num)


def cambiar_estado(num: str, estado: str, **extra) -> None:
    d = _leer(); d["cotizaciones"][num].update(estado=estado, **extra); _guardar(d)
