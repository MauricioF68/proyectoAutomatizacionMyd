"""Único punto donde se instancia un modelo. Regla: nadie más crea modelos."""
import os, re
from typing import Any

OBRA_KW = ("media tensión", "media tension", "electrificación", "electrificacion", "metrado", "obra", "subestación", "subestacion", "poste")


class ExtractorLocal:
    """Extractor determinista (sin red). Sirve de modelo falso en tests y de respaldo sin API key."""

    def extract(self, texto: str) -> dict[str, Any]:
        t = texto.lower()
        ruc = re.search(r"\b(\d{11})\b", texto)
        emp = re.search(r"((?:[A-ZÁÉÍÓÚ][\wÁÉÍÓÚáéíóú&]*\s+)+S\.A\.C?\.?)", texto)
        items: list[dict] = []
        pot = re.search(r"(\d+)\s*(kw|hp)", t)
        servicio = "correctivo" if any(k in t for k in ("correctivo", "falla", "tiristor")) else "preventivo"
        if "variador" in t or "vf" in t:
            items.append({"equipo": "variador", "potencia": f"{pot.group(1)}{pot.group(2)}" if pot else None, "servicio": servicio})
        if "tablero" in t:
            items.append({"equipo": "tablero", "potencia": None, "servicio": "preventivo"})
        es_obra = any(k in t for k in OBRA_KW)
        conf = 0.95 if (items and (pot or not any(i["equipo"] == "variador" for i in items))) else 0.55
        if es_obra:
            conf = 0.30
        return {"empresa": emp.group(1).strip() if emp else None, "ruc": ruc.group(1) if ruc else None,
                "items": items, "es_obra": es_obra, "confianza": conf}


def get_llm():
    """Devuelve el extractor. Con ANTHROPIC_API_KEY se puede enchufar un modelo real aquí."""
    if os.getenv("MYD_LLM", "local") != "local":
        raise NotImplementedError("Conectar aquí el modelo real con la misma interfaz .extract(texto)")
    return ExtractorLocal()
