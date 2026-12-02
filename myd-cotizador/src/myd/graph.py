"""Grafos LangGraph de MYD.

P01 + P02 (recepción y cotización):
  extraer -> decidir -> {pedir_datos | escalar | verificar_duplicado}
  verificar_duplicado -> {FIN | borrador} -> [PAUSA HITL] revision_humana
  revision_humana -> {enviar | ajustar -> revision_humana | rechazar | escalar_revision}

P03 (aceptación y agenda):
  interpretar_aceptacion -> {FIN | [PAUSA HITL] agendar}

Principios aplicados (S9, S10): estado tipado; los nodos devuelven parches; las aristas deciden;
todo ciclo tiene corte (MAX_INTENTOS_REVISION); checkpointer persistente; interrupt_before en
las acciones irreversibles; las acciones irreversibles son idempotentes.
"""
from __future__ import annotations

import operator
import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from . import catalogo, config, entrega, registro, respuestas
from .contratos import Aprobacion
from .decision import BORRADOR_RAPIDO, BORRADOR_REVISION, ESCALAR, PEDIR_DATOS, decidir
from .integraciones import get_calendario
from .integraciones.calendario import escribir_ics
from .llm import get_llm
from .observabilidad import trazado
from .pricing import (
    alertas_precio,
    armar_lineas,
    buscar_paquete,
    calcular,
    cargar_catalogo,
    cargar_condiciones,
    componer,
    contexto_comercial,
    solo_servicios,
    totales_texto,
)


class EstadoCotizacion(TypedDict, total=False):
    tenant_id: str
    thread_id: str
    texto: str
    canal: str
    remitente: str         # correo del cliente (si llegó por Gmail)
    correo_ref: dict       # hilo y Message-ID para responder en el mismo hilo
    ext: dict
    paquetes: list
    lineas: list
    totales: dict          # montos como texto "1781.80"
    alertas: list
    contexto: dict         # recargos, descuentos, zona y cliente que aplican (para recalcular tras un ajuste)
    decision: str
    motivo: str
    numero: str
    aprobacion: dict | None
    intentos: int
    resultado: str
    mensaje: str
    pdf: str
    trazas: Annotated[list, operator.add]   # acumula


# ------------------------------- P01 + P02 -------------------------------------------------

@trazado("extraer")
def n_extraer(s: EstadoCotizacion) -> dict:
    ext = get_llm().extract(s["texto"])
    cat = cargar_catalogo(s["tenant_id"])
    cli = catalogo.cliente(s["tenant_id"], ext.get("ruc"))
    if cli:                                   # cliente conocido: la razón social sale de la base, no del texto
        ext["empresa"] = cli["razon_social"]
    return {"ext": ext, "paquetes": [buscar_paquete(i, cat) for i in ext["items"]], "intentos": 0}


@trazado("decidir")
def n_decidir(s: EstadoCotizacion) -> dict:
    t = s["tenant_id"]
    cond, cat, ext = cargar_condiciones(t), cargar_catalogo(t), s["ext"]
    ctx = contexto_comercial({**ext, "_texto": s["texto"]}, cat, catalogo.cliente(t, ext.get("ruc")))
    lineas: list = []
    totales = None
    if ext["items"] and all(s["paquetes"]) and not ext["es_obra"] and not ctx["fuera_de_cobertura"]:
        lineas = componer(armar_lineas(ext["items"], s["paquetes"]), ctx)
        totales = calcular(lineas, cat["igv"])
    alertas = alertas_precio(lineas, ctx["margen_minimo"])
    d, motivo = decidir(ext, s["paquetes"], cond["umbral_monto_admin_usd"],
                        float(totales["total"]) if totales else None, alertas, ctx)
    out: dict[str, Any] = {"decision": d, "motivo": motivo, "lineas": lineas, "alertas": alertas, "contexto": ctx}
    if totales:
        out["totales"] = totales_texto(totales)
    return out


def ruta_decision(s: EstadoCotizacion) -> str:
    return {PEDIR_DATOS: "pedir_datos", ESCALAR: "escalar"}.get(s["decision"], "verificar_duplicado")


@trazado("pedir_datos")
def n_pedir(s: EstadoCotizacion) -> dict:
    faltan = s["motivo"].replace("Faltan: ", "")
    registro.registrar_evento(s["tenant_id"], None, "datos_incompletos", faltan=faltan, remitente=s.get("remitente"))
    texto = respuestas.texto_pedir_datos(faltan)
    if s.get("remitente"):
        respuestas.proponer(s["tenant_id"], "pedir_datos", s["remitente"], "Re: su solicitud de cotización", texto,
                            ref=s.get("correo_ref"))
    return {"resultado": "datos_incompletos", "mensaje": texto}


@trazado("escalar")
def n_escalar(s: EstadoCotizacion) -> dict:
    registro.registrar_evento(s["tenant_id"], None, "escalada", motivo=s["motivo"], texto=s["texto"][:300])
    return {"resultado": "escalada", "mensaje": f"Escalada al administrador: {s['motivo']}"}


@trazado("verificar_duplicado")
def n_duplicado(s: EstadoCotizacion) -> dict:
    dup = registro.duplicado(s["tenant_id"], s["ext"]["ruc"], s["ext"]["items"])
    if dup:
        if s.get("remitente"):
            respuestas.proponer(s["tenant_id"], "duplicado", s["remitente"], f"Re: cotización {dup}",
                                respuestas.texto_duplicado(dup), numero=dup, ref=s.get("correo_ref"))
        return {"resultado": "duplicado", "numero": dup, "mensaje": f"Ya existe la cotización {dup} para esta solicitud."}
    return {}


def ruta_duplicado(s: EstadoCotizacion) -> str:
    return "fin" if s.get("resultado") == "duplicado" else "borrador"


@trazado("borrador")
def n_borrador(s: EstadoCotizacion) -> dict:
    num = registro.siguiente_numero(s["tenant_id"], cargar_condiciones(s["tenant_id"]))
    ext = s["ext"]
    registro.guardar(s["tenant_id"], num,
                     {"empresa": ext["empresa"], "ruc": ext["ruc"], "clave": registro.clave(ext["ruc"], ext["items"]),
                      "canal": s.get("canal"), "lineas": s["lineas"], "totales": s["totales"], "alertas": s["alertas"],
                      "observaciones": ext.get("observaciones", ""), "contexto": s.get("contexto", {}),
                      "ciudad": ext.get("ciudad"), "urgente": ext.get("urgente", False),
                      "remitente": s.get("remitente"), "correo_ref": s.get("correo_ref"), "texto": s["texto"][:4000]},
                     decision=s["decision"], motivo=s["motivo"], thread_id=s["thread_id"])
    nivel = "revisión rápida" if s["decision"] == BORRADOR_RAPIDO else "revisión completa"
    return {"numero": num, "resultado": "pendiente_aprobacion", "aprobacion": None,
            "mensaje": f"Borrador {num} listo para {nivel}. Requiere aprobación humana antes de enviarse."}


@trazado("revision_humana")
def n_revision(s: EstadoCotizacion) -> dict:
    # Se ejecuta solo después de la pausa (interrupt_before). La decisión humana llega en s["aprobacion"].
    if not s.get("aprobacion"):
        raise ValueError("Se reanudó la revisión sin una decisión humana")
    Aprobacion.model_validate(s["aprobacion"])
    return {}


def ruta_revision(s: EstadoCotizacion) -> str:
    a = s["aprobacion"] or {}
    if a.get("aprobado") and not a.get("precios"):
        return "enviar"
    if a.get("precios"):
        return "ajustar" if s.get("intentos", 0) < config.MAX_INTENTOS_REVISION else "escalar_revision"
    return "rechazar"


@trazado("ajustar")
def n_ajustar(s: EstadoCotizacion) -> dict:
    precios = {k: Decimal(str(v)) for k, v in (s["aprobacion"] or {}).get("precios", {}).items()}
    servicios = [{**l, "precio_venta": f"{precios.get(l['id'], Decimal(str(l['precio_venta']))):.2f}"} for l in solo_servicios(s["lineas"])]
    ctx = s.get("contexto") or {}
    lineas = componer(servicios, ctx)           # recargos y descuentos se recalculan sobre los precios nuevos
    totales = totales_texto(calcular(lineas, cargar_catalogo(s["tenant_id"])["igv"]))
    alertas = alertas_precio(lineas, ctx.get("margen_minimo"))
    cot = registro.obtener(s["tenant_id"], s["numero"]) or {}
    datos = {k: cot[k] for k in ("empresa", "ruc", "clave", "canal", "observaciones", "contexto", "ciudad", "urgente",
                                 "remitente", "correo_ref", "texto") if k in cot}
    registro.guardar(s["tenant_id"], s["numero"], {**datos, "lineas": lineas, "totales": totales, "alertas": alertas},
                     decision=BORRADOR_REVISION, motivo="Ajuste de precios del administrador", thread_id=s["thread_id"])
    registro.registrar_evento(s["tenant_id"], s["numero"], "precios_ajustados",
                              actor=(s["aprobacion"] or {}).get("aprobador", "?"), alertas=alertas)
    return {"lineas": lineas, "totales": totales, "alertas": alertas, "intentos": s.get("intentos", 0) + 1,
            "aprobacion": None, "decision": BORRADOR_REVISION, "resultado": "pendiente_aprobacion",
            "mensaje": f"Borrador {s['numero']} ajustado; vuelve a la bandeja de aprobación."}


@trazado("enviar")
def n_enviar(s: EstadoCotizacion) -> dict:
    a = s["aprobacion"] or {}
    return entrega.enviar_cotizacion(s["tenant_id"], s["numero"], a.get("aprobador", "?"), a.get("feedback", ""))


@trazado("rechazar")
def n_rechazar(s: EstadoCotizacion) -> dict:
    a = s["aprobacion"] or {}
    cot = registro.cambiar_estado(s["tenant_id"], s["numero"], "rechazada", actor=a.get("aprobador", "?"), feedback=a.get("feedback", ""))
    if cot.get("remitente"):
        respuestas.proponer(s["tenant_id"], "rechazo", cot["remitente"], f"Re: cotización {s['numero']}",
                            respuestas.texto_rechazo(s["numero"], ""), numero=s["numero"], ref=cot.get("correo_ref"))
    return {"resultado": "rechazada", "mensaje": f"Cotización {s['numero']} rechazada: {a.get('feedback') or 'sin comentario'}"}


@trazado("escalar_revision")
def n_escalar_revision(s: EstadoCotizacion) -> dict:
    registro.cambiar_estado(s["tenant_id"], s["numero"], "escalada", actor="sistema",
                            motivo=f"Se alcanzó el límite de {config.MAX_INTENTOS_REVISION} ajustes")
    return {"resultado": "escalada", "mensaje": f"{s['numero']} escalada al gerente tras {config.MAX_INTENTOS_REVISION} ajustes."}


def construir_cotizacion(checkpointer):
    g = StateGraph(EstadoCotizacion)
    for nombre, fn in [("extraer", n_extraer), ("decidir", n_decidir), ("pedir_datos", n_pedir), ("escalar", n_escalar),
                       ("verificar_duplicado", n_duplicado), ("borrador", n_borrador), ("revision_humana", n_revision),
                       ("ajustar", n_ajustar), ("enviar", n_enviar), ("rechazar", n_rechazar),
                       ("escalar_revision", n_escalar_revision)]:
        g.add_node(nombre, fn)
    g.add_edge(START, "extraer")
    g.add_edge("extraer", "decidir")
    g.add_conditional_edges("decidir", ruta_decision,
                            {"pedir_datos": "pedir_datos", "escalar": "escalar", "verificar_duplicado": "verificar_duplicado"})
    g.add_conditional_edges("verificar_duplicado", ruta_duplicado, {"fin": END, "borrador": "borrador"})
    g.add_edge("borrador", "revision_humana")
    g.add_conditional_edges("revision_humana", ruta_revision,
                            {"enviar": "enviar", "ajustar": "ajustar", "rechazar": "rechazar", "escalar_revision": "escalar_revision"})
    g.add_edge("ajustar", "revision_humana")
    for n in ("pedir_datos", "escalar", "enviar", "rechazar", "escalar_revision"):
        g.add_edge(n, END)
    return g.compile(checkpointer=checkpointer, interrupt_before=["revision_humana"])


# ------------------------------- P03 -------------------------------------------------------

class EstadoAgenda(TypedDict, total=False):
    tenant_id: str
    thread_id: str
    texto: str
    remitente: str
    correo_ref: dict
    numero: str
    oc: str | None
    tecnico: dict
    fecha: str
    nota_fecha: str
    confirmacion: dict | None
    resultado: str
    mensaje: str
    ics: str
    evento: dict
    trazas: Annotated[list, operator.add]


def fecha_valida(propuesta: date | None, hoy: date | None = None) -> tuple[date, str]:
    """Regla de negocio: la visita es en día hábil (lunes a sábado) y al menos 2 días después de hoy."""
    hoy = hoy or date.today()
    minima = hoy + timedelta(days=2)
    nota = ""
    f = propuesta or hoy + timedelta(days=7)
    if propuesta is None:
        nota = "El cliente no indicó fecha: se propone una."
    elif propuesta < minima:
        nota = f"La fecha pedida ({propuesta}) ya pasó o es muy próxima: se propone otra."
        f = minima
    while f.weekday() == 6:
        f += timedelta(days=1)
        nota = nota or "La fecha pedida cae domingo: se propone el lunes."
    return f, nota


@trazado("interpretar_aceptacion")
def n_interpretar(s: EstadoAgenda) -> dict:
    m = re.search(r"DT-\d{2}-\d{3}", s["texto"])
    cot = registro.obtener(s["tenant_id"], m.group()) if m else None
    if cot is None:
        registro.registrar_evento(s["tenant_id"], None, "aceptacion_sin_cotizacion", texto=s["texto"][:300])
        return {"resultado": "sin_cotizacion", "mensaje": "No se encontró la cotización referida: pasa a revisión humana."}
    num = m.group()  # type: ignore[union-attr]
    if cot["estado"] != "enviada":
        return {"resultado": "estado_invalido", "numero": num, "mensaje": f"{num} está en estado '{cot['estado']}', no 'enviada'."}
    fecha, nota = fecha_valida(leer_fecha(s["texto"]))
    oc = re.search(r"OC-\d+", s["texto"])
    registro.cambiar_estado(s["tenant_id"], num, "aceptada", actor="cliente", oc=oc.group() if oc else None,
                            agenda_thread=s["thread_id"], correo_aceptacion=s.get("remitente"))
    if cot.get("ruc"):
        catalogo.sumar_aceptada(s["tenant_id"], cot["ruc"], cot.get("empresa") or "", s.get("remitente") or cot.get("remitente"))
    tec = asignar_tecnico(s["tenant_id"], cot)
    return {"numero": num, "oc": oc.group() if oc else None, "fecha": fecha.isoformat(), "nota_fecha": nota,
            "resultado": "pendiente_confirmacion", "tecnico": tec,
            "mensaje": f"{num} aceptada. Visita propuesta: {fecha.isoformat()} con {tec.get('nombre', 'técnico por asignar')}. "
                       f"{nota} Requiere confirmación humana."}


def ruta_aceptacion(s: EstadoAgenda) -> str:
    return "agendar" if s.get("resultado") == "pendiente_confirmacion" else "fin"


@trazado("agendar")
def n_agendar(s: EstadoAgenda) -> dict:
    c = s.get("confirmacion") or {}
    if not c.get("aprobado"):
        registro.registrar_evento(s["tenant_id"], s["numero"], "agenda_rechazada", actor=c.get("aprobador", "?"))
        return {"resultado": "agenda_rechazada", "mensaje": "La programación no se confirmó; coordinar manualmente con el cliente."}
    cot = registro.obtener(s["tenant_id"], s["numero"])
    if cot and cot["estado"] == "agendada":           # idempotencia
        return {"resultado": "agendada", "ics": cot.get("ics", ""), "mensaje": f"{s['numero']} ya estaba agendada."}
    fecha = date.fromisoformat(c.get("fecha") or s["fecha"])
    tec = c.get("tecnico") or s.get("tecnico") or {}
    titulo = f"Visita {s['numero']} - {cot['empresa'] if cot else ''}"
    descripcion = (f"Cotización {s['numero']} (OC {s.get('oc') or 'sin OC'}).\nTécnico: {tec.get('nombre', 'por asignar')}.\n"
                   f"Servicios: " + "; ".join(l["nombre"] for l in (cot or {}).get("lineas", []) if l.get("tipo", "servicio") == "servicio"))
    lugar = f"Planta del cliente{', ' + cot['ciudad'].title() if cot and cot.get('ciudad') else ''}"
    ics = escribir_ics(config.SALIDA / s["tenant_id"] / f"{s['numero']}.ics", f"{s['numero']}-{s['tenant_id']}@myd",
                       titulo, fecha, descripcion, lugar)
    invitados = [tec["correo"]] if tec.get("correo") else []
    try:
        ev = get_calendario().crear_evento(s["tenant_id"], s["numero"], titulo, fecha, descripcion, lugar, invitados)
    except Exception as e:  # noqa: BLE001 - el .ics queda como respaldo; el error se ve en el registro
        registro.registrar_evento(s["tenant_id"], s["numero"], "calendario_fallido", error=f"{type(e).__name__}: {e}")
        ev = {"id": None, "enlace": "", "proveedor": "error"}
    registro.cambiar_estado(s["tenant_id"], s["numero"], "agendada", actor=c.get("aprobador", "?"),
                            agenda=fecha.isoformat(), ics=str(ics), tecnico=tec, evento_calendario=ev)
    destino = s.get("remitente") or (cot or {}).get("remitente")
    if destino:
        try:
            from .integraciones import get_correo
            get_correo().enviar(destino, f"Visita técnica confirmada - {s['numero']}",
                                respuestas.texto_visita(s["numero"], fecha.isoformat(), tec.get("nombre", "por confirmar")) + respuestas.FIRMA,
                                ics, s.get("correo_ref") or (cot or {}).get("correo_ref"))
        except Exception as e:  # noqa: BLE001
            registro.registrar_evento(s["tenant_id"], s["numero"], "envio_fallido", error=f"{type(e).__name__}: {e}")
    return {"resultado": "agendada", "ics": str(ics), "fecha": fecha.isoformat(), "evento": ev,
            "mensaje": f"{s['numero']} agendada para el {fecha.isoformat()} con {tec.get('nombre', 'técnico por asignar')}."}


MESES = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                      "septiembre", "octubre", "noviembre", "diciembre"], 1)} | {"setiembre": 9}


def leer_fecha(texto: str, hoy: date | None = None) -> date | None:
    """Fecha pedida por el cliente: 2026-12-10, 10/12/2026, 10/12 o '10 de diciembre'. Sin año: la próxima."""
    hoy = hoy or date.today()
    t = texto.lower()
    try:
        if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if m := re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t):
            d, mes, a = int(m.group(1)), int(m.group(2)), m.group(3)
        elif m := re.search(r"\b(\d{1,2}) de (" + "|".join(MESES) + r")(?: (?:de|del) (\d{4}))?", t):
            d, mes, a = int(m.group(1)), MESES[m.group(2)], m.group(3)
        else:
            return None
        if a:
            return date(int(a) + (2000 if len(a) == 2 else 0), mes, d)
        f = date(hoy.year, mes, d)
        return f if f >= hoy else date(hoy.year + 1, mes, d)
    except ValueError:
        return None


def asignar_tecnico(tenant_id: str, cot: dict) -> dict:
    """Técnico con la especialidad del primer servicio; prefiere la zona del cliente y el de menos visitas agendadas."""
    lineas = [l for l in cot.get("lineas", []) if l.get("tipo", "servicio") == "servicio"]
    paquetes = {p["id"]: p for p in cargar_catalogo(tenant_id)["paquetes"]}
    equipo = paquetes.get(lineas[0]["id"], {}).get("equipo") if lineas else None
    candidatos = catalogo.tecnicos(tenant_id, equipo) or catalogo.tecnicos(tenant_id)
    if not candidatos:
        return {}
    carga = {}
    for c in registro.listar(tenant_id, "agendada"):
        cod = (c.get("tecnico") or {}).get("codigo")
        carga[cod] = carga.get(cod, 0) + 1
    ciudad = cot.get("ciudad") or "guadalupe"
    elegido = min(candidatos, key=lambda t: (t["zona"] != ciudad, carga.get(t["codigo"], 0), t["codigo"]))
    return {k: elegido[k] for k in ("codigo", "nombre", "correo", "zona")}


def construir_agenda(checkpointer):
    g = StateGraph(EstadoAgenda)
    g.add_node("interpretar_aceptacion", n_interpretar)
    g.add_node("agendar", n_agendar)
    g.add_edge(START, "interpretar_aceptacion")
    g.add_conditional_edges("interpretar_aceptacion", ruta_aceptacion, {"agendar": "agendar", "fin": END})
    g.add_edge("agendar", END)
    return g.compile(checkpointer=checkpointer, interrupt_before=["agendar"])
