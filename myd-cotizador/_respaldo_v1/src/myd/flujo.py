"""Compuerta HITL (aprobar y generar PDF) y P03 (aceptación y agenda)."""
import re
from datetime import datetime, timedelta
from pathlib import Path
from . import registro
from .pdf import generar_pdf
from .pricing import cargar_condiciones

SALIDA = Path(__file__).resolve().parents[2] / "salida"


def aprobar(num: str, aprobador: str = "administrador") -> Path:
    cot = registro.obtener(num)
    if cot is None or cot["estado"] != "borrador":
        raise ValueError("Solo se aprueban cotizaciones en estado borrador")
    cot = {**cot, "totales": {k: float(v) for k, v in cot["totales"].items()}}
    ruta = generar_pdf(num, cot, cargar_condiciones(), SALIDA / f"{num}.pdf")
    registro.cambiar_estado(num, "enviada", aprobador=aprobador)
    return ruta


def procesar_aceptacion(texto: str) -> dict:
    m = re.search(r"DT-\d{2}-\d{3}", texto)
    if not m or registro.obtener(m.group()) is None:
        return {"resultado": "sin_cotizacion", "mensaje": "No se encontró la cotización referida: revisión humana."}
    num = m.group()
    if registro.obtener(num)["estado"] != "enviada":
        return {"resultado": "estado_invalido", "mensaje": f"{num} no está en estado 'enviada'."}
    f = re.search(r"\d{4}-\d{2}-\d{2}", texto)
    inicio = datetime.fromisoformat(f.group()) if f else datetime.now() + timedelta(days=7)
    oc = re.search(r"OC-\d+", texto)
    ics = SALIDA / f"{num}.ics"
    ics.write_text("BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\n"
                   f"SUMMARY:Mantenimiento {num} - {registro.obtener(num)['empresa']}\n"
                   f"DTSTART:{inicio.strftime('%Y%m%dT080000')}\nDTEND:{inicio.strftime('%Y%m%dT170000')}\n"
                   "LOCATION:Instalaciones del cliente\nEND:VEVENT\nEND:VCALENDAR\n", encoding="utf-8")
    registro.cambiar_estado(num, "aprobada_cliente", oc=oc.group() if oc else None, agenda=inicio.date().isoformat())
    return {"resultado": "agendada", "numero": num, "ics": str(ics), "mensaje": f"{num} aceptada; mantenimiento agendado el {inicio.date()}."}
