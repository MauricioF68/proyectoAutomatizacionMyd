"""Grafo LangGraph P01 (recepción) + P02 (cotización). Termina en 'pendiente de aprobación humana' (HITL)."""
from typing import TypedDict, Any
from langgraph.graph import StateGraph, END
from . import registro
from .llm import get_llm
from .pricing import cargar_catalogo, cargar_condiciones, buscar_paquete, calcular, alertas_precio
from .decision import decidir, ESCALAR, PEDIR_DATOS


class Estado(TypedDict, total=False):
    texto: str
    canal: str
    ext: dict
    paquetes: list
    lineas: list
    totales: dict
    alertas: list
    decision: str
    motivo: str
    numero: str
    resultado: str
    mensaje: str


def n_extraer(s: Estado) -> Estado:
    ext = get_llm().extract(s["texto"])
    cat = cargar_catalogo()
    return {"ext": ext, "paquetes": [buscar_paquete(i, cat) for i in ext["items"]]}


def n_decidir(s: Estado) -> Estado:
    cond = cargar_condiciones()
    lineas, totales = [], None
    if s["ext"]["items"] and all(s["paquetes"]) and not s["ext"]["es_obra"]:
        lineas = [{"id": p["id"], "nombre": p["nombre"], "incluye": p["incluye"], "cantidad": 1,
                   "precio_lista": p["precio_lista"], "precio_venta": p["precio_lista"]} for p in s["paquetes"]]
        totales = calcular(lineas, cargar_catalogo()["igv"])
    d, motivo = decidir(s["ext"], s["paquetes"], cond["umbral_monto_admin_usd"], float(totales["total"]) if totales else None)
    out: Estado = {"decision": d, "motivo": motivo, "lineas": lineas}
    if totales:
        out.update(totales=totales, alertas=alertas_precio(lineas))
    return out


def ruta(s: Estado) -> str:
    return {PEDIR_DATOS: "pedir_datos", ESCALAR: "escalar"}.get(s["decision"], "duplicados")


def n_pedir(s: Estado) -> Estado:
    return {"resultado": "datos_incompletos", "mensaje": f"Estimado cliente, para cotizar necesitamos: {s['motivo'].replace('Faltan: ', '')}."}


def n_escalar(s: Estado) -> Estado:
    return {"resultado": "escalada", "mensaje": f"Escalada al administrador: {s['motivo']}"}


def n_duplicados(s: Estado) -> Estado:
    dup = registro.duplicado(s["ext"]["ruc"], s["ext"]["items"])
    if dup:
        return {"resultado": "duplicado", "mensaje": f"Ya existe la cotización {dup} para esta solicitud."}
    return {}


def ruta_dup(s: Estado) -> str:
    return "fin" if s.get("resultado") == "duplicado" else "borrador"


def n_borrador(s: Estado) -> Estado:
    cond = cargar_condiciones()
    num = registro.siguiente_numero(cond)
    registro.guardar(num, {"empresa": s["ext"]["empresa"], "ruc": s["ext"]["ruc"], "clave": registro.clave(s["ext"]["ruc"], s["ext"]["items"]),
                           "lineas": s["lineas"], "totales": {k: str(v) for k, v in s["totales"].items()}, "estado": "borrador",
                           "alertas": s.get("alertas", [])})
    return {"numero": num, "resultado": "pendiente_aprobacion", "mensaje": f"Borrador {num} listo. Requiere aprobación humana antes de enviarse."}


def construir():
    g = StateGraph(Estado)
    for nombre, fn in [("extraer", n_extraer), ("decidir", n_decidir), ("pedir_datos", n_pedir), ("escalar", n_escalar),
                       ("duplicados", n_duplicados), ("borrador", n_borrador)]:
        g.add_node(nombre, fn)
    g.set_entry_point("extraer")
    g.add_edge("extraer", "decidir")
    g.add_conditional_edges("decidir", ruta, {"pedir_datos": "pedir_datos", "escalar": "escalar", "duplicados": "duplicados"})
    g.add_conditional_edges("duplicados", ruta_dup, {"fin": END, "borrador": "borrador"})
    for n in ("pedir_datos", "escalar", "borrador"):
        g.add_edge(n, END)
    return g.compile()


def procesar(texto: str, canal: str = "correo") -> Estado:
    return construir().invoke({"texto": texto, "canal": canal})
