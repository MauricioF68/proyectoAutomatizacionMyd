"""Capa de decisión: una probabilidad NUNCA otorga autorización; la política determinista manda."""
from decision.umbrales import TAU_AUTO, TAU_REV

PEDIR_DATOS, ESCALAR, BORRADOR_RAPIDO, BORRADOR_REVISION = "PEDIR_DATOS", "ESCALAR", "BORRADOR_RAPIDO", "BORRADOR_REVISION"


def decidir(ext: dict, paquetes: list, monto_umbral: float, total: float | None = None) -> tuple[str, str]:
    if ext["es_obra"]:
        return ESCALAR, "Obra / metrado: se escala al administrador sin calcular"
    faltan = [c for c in ("empresa", "ruc") if not ext.get(c)]
    if not ext["items"]:
        faltan.append("equipo y servicio")
    if faltan:
        return PEDIR_DATOS, "Faltan: " + ", ".join(faltan)
    if any(p is None for p in paquetes):
        return ESCALAR, "Equipo o potencia fuera del catálogo estándar"
    p = ext["confianza"]
    if p < TAU_REV:
        return ESCALAR, f"Confianza {p:.2f} < {TAU_REV}"
    if p < TAU_AUTO or (total is not None and total > monto_umbral):
        return BORRADOR_REVISION, "Revisión completa del administrador"
    return BORRADOR_RAPIDO, "Borrador listo; igual requiere aprobación humana antes de enviar"
