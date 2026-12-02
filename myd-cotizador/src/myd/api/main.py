"""API de MYD Cotizador para la interfaz React.

  uvicorn myd.api.main:app --reload --port 8000      (desde la raíz, con PYTHONPATH=src;.)
  o:  python scripts/api.py

Roles: vendedor (consulta y registra solicitudes), aprobador (aprueba, responde, agenda, reclasifica),
administrador (además edita tarifas y usuarios). El aprobador de cada acción es el usuario autenticado,
no un nombre escrito a mano (trazabilidad, invariante 8).
"""
from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import bandeja, catalogo, config, registro, servicio
from ..pricing import cargar_catalogo
from . import reportes, usuarios

app = FastAPI(title="MYD Cotizador API", version="3.0", description="Ventanilla HTTP sobre servicio.py")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
_bearer = HTTPBearer(auto_error=False)


# ------------------------------- sesión y roles --------------------------------------------

def usuario_actual(cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> dict:
    if cred is None:
        raise HTTPException(401, "Inicia sesión")
    try:
        return usuarios.leer_token(cred.credentials)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(401, "Sesión vencida o no válida") from e


def requiere(rol: str):
    def dep(u: Annotated[dict, Depends(usuario_actual)]) -> dict:
        if usuarios.ROLES[u["rol"]] < usuarios.ROLES[rol]:
            raise HTTPException(403, f"Esta acción necesita el rol {rol}")
        return u
    return dep


Usuario = Annotated[dict, Depends(usuario_actual)]
Aprobador = Annotated[dict, Depends(requiere("aprobador"))]
Admin = Annotated[dict, Depends(requiere("administrador"))]


def _error(e: Exception) -> HTTPException:
    return HTTPException(400, str(e))


class Login(BaseModel):
    usuario: str
    clave: str


@app.post("/api/auth/login")
def login(d: Login) -> dict:
    u = usuarios.autenticar(d.usuario, d.clave)
    if u is None:
        raise HTTPException(401, "Usuario o clave incorrectos")
    return {"token": usuarios.emitir_token(u), "usuario": u}


@app.get("/api/yo")
def yo(u: Usuario) -> dict:
    return u


# ------------------------------- panel ------------------------------------------------------

@app.get("/api/resumen")
def resumen(u: Usuario) -> dict:
    t = u["tenant_id"]
    hoy = date.today().isoformat()
    rep = reportes.generar(t)
    return {"totales": rep["totales"], "hoy": reportes.generar(t, hoy, hoy)["totales"],
            "por_estado": rep["por_estado"], "serie": reportes.generar(t, agrupar="dia")["serie"][-14:],
            "pendientes": len(servicio.pendientes(t)), "respuestas_pendientes": len(servicio.respuestas_pendientes(t)),
            "correos_dudosos": len(bandeja.listar(t, "pendiente_revision")),
            "por_agendar": len(registro.listar(t, "aceptada")),
            "modos": {"modelo": config.MODELO, "correo": os.getenv("MYD_CORREO", "simulado"),
                      "calendario": os.getenv("MYD_CALENDARIO", "simulado")}}


# ------------------------------- cotizaciones ----------------------------------------------

@app.get("/api/cotizaciones")
def cotizaciones(u: Usuario, estado: str | None = None) -> list[dict]:
    return registro.listar(u["tenant_id"], estado)


@app.get("/api/cotizaciones/{numero}")
def cotizacion(numero: str, u: Usuario) -> dict:
    c = registro.obtener(u["tenant_id"], numero)
    if c is None:
        raise HTTPException(404, "No existe")
    return {**c, "eventos": registro.eventos(u["tenant_id"], numero)}


@app.get("/api/cotizaciones/{numero}/pdf")
def pdf(numero: str, u: Usuario) -> FileResponse:
    c = registro.obtener(u["tenant_id"], numero)
    if c is None:
        raise HTTPException(404, "No existe")
    ruta = Path(c.get("pdf") or "")
    if not c.get("pdf") or not ruta.exists():
        from ..pdf import generar_pdf
        from ..pricing import cargar_condiciones
        ruta = generar_pdf(numero, c, cargar_condiciones(u["tenant_id"]), config.SALIDA / u["tenant_id"] / "borradores" / f"{numero}.pdf")
    if config.SALIDA.resolve() not in ruta.resolve().parents:
        raise HTTPException(403, "Ruta no permitida")
    return FileResponse(ruta, media_type="application/pdf", filename=ruta.name)


class Solicitud(BaseModel):
    texto: str = Field(min_length=10, max_length=8000)
    canal: Literal["correo", "whatsapp", "web"] = "web"
    remitente: str | None = None


@app.post("/api/solicitudes")
def nueva_solicitud(d: Solicitud, u: Usuario) -> dict:
    r = servicio.procesar_solicitud(d.texto, d.canal, u["tenant_id"], remitente=d.remitente)
    registro.registrar_evento(u["tenant_id"], r.get("numero"), "solicitud_manual", actor=u["usuario"], canal=d.canal)
    return r


class Revision(BaseModel):
    aprobado: bool
    feedback: str = ""
    precios: dict[str, Decimal] = {}


@app.post("/api/cotizaciones/{numero}/revision")
def revisar(numero: str, d: Revision, u: Aprobador) -> dict:
    if d.precios and not d.feedback.strip():   # invariante 5: todo cambio de precio se explica
        raise HTTPException(400, "Indica el motivo del cambio de precio")
    try:
        return servicio.revisar_cotizacion(numero, {"aprobado": d.aprobado and not d.precios, "aprobador": u["usuario"],
                                                    "feedback": d.feedback, "precios": d.precios}, u["tenant_id"])
    except ValueError as e:
        raise _error(e) from e


@app.post("/api/cotizaciones/{numero}/reintentar")
def reintentar(numero: str, u: Aprobador) -> dict:
    try:
        return servicio.reintentar_envio(numero, u["usuario"], u["tenant_id"])
    except ValueError as e:
        raise _error(e) from e


# ------------------------------- correos y respuestas --------------------------------------

@app.get("/api/correos")
def correos(u: Usuario, estado: str | None = None) -> list[dict]:
    return bandeja.listar(u["tenant_id"], estado)


@app.post("/api/correos/revisar")
def revisar_bandeja(u: Aprobador) -> list[dict]:
    return bandeja.procesar_nuevos(u["tenant_id"])


class Reclasificar(BaseModel):
    tipo: Literal["solicitud", "aceptacion", "dudoso", "no_relacionado"]


@app.post("/api/correos/{mensaje_id}/reclasificar")
def reclasificar(mensaje_id: str, d: Reclasificar, u: Aprobador) -> dict:
    try:
        return bandeja.reclasificar(mensaje_id, d.tipo, u["usuario"], u["tenant_id"])
    except ValueError as e:
        raise _error(e) from e


@app.get("/api/respuestas")
def respuestas_pendientes(u: Usuario) -> list[dict]:
    return servicio.respuestas_pendientes(u["tenant_id"])


class Resolver(BaseModel):
    aprobado: bool
    cuerpo: str | None = None


@app.post("/api/respuestas/{rid}")
def resolver(rid: str, d: Resolver, u: Aprobador) -> dict:
    try:
        return servicio.resolver_respuesta(rid, d.aprobado, u["usuario"], u["tenant_id"], d.cuerpo)
    except ValueError as e:
        raise _error(e) from e


# ------------------------------- bandeja de solicitudes ------------------------------------

def _sin_confianza(c: dict, u: dict) -> dict:
    """La clasificación del modelo (confianza y motivo) solo la ve el administrador."""
    if u["rol"] != "administrador":
        c = {k: v for k, v in c.items() if k not in ("confianza", "motivo_clasificacion")}
    return c


@app.get("/api/bandeja")
def bandeja_casos(u: Usuario, pestana: Literal["solicitudes", "por_revisar", "aceptaciones", "archivados"] = "solicitudes",
                  todos: bool = False) -> dict:
    r = servicio.bandeja_casos(u["tenant_id"], pestana, todos)
    return {**r, "casos": [_sin_confianza(c, u) for c in r["casos"]]}


@app.get("/api/bandeja/{mensaje_id}")
def caso(mensaje_id: str, u: Usuario) -> dict:
    try:
        return _sin_confianza(servicio.caso(mensaje_id, u["tenant_id"]), u)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


class ItemDatos(BaseModel):
    equipo: Literal["variador", "tablero", "motor", "arrancador", "plc", "banco_condensadores"]
    potencia: str | None = Field(default=None, max_length=12)
    servicio: Literal["preventivo", "correctivo", "diagnostico", "instalacion", "termografia"] = "preventivo"
    cantidad: int = Field(default=1, ge=1, le=50)


class Completar(BaseModel):
    empresa: str = Field(default="", max_length=200)
    ruc: str = Field(pattern=r"^\d{11}$")
    ciudad: str | None = Field(default=None, max_length=60)
    urgente: bool = False
    items: list[ItemDatos] = Field(min_length=1, max_length=20)


@app.post("/api/bandeja/{mensaje_id}/completar")
def completar(mensaje_id: str, d: Completar, u: Aprobador) -> dict:
    try:
        return servicio.completar_datos(mensaje_id, d.model_dump(), u["usuario"], u["tenant_id"])
    except ValueError as e:
        raise _error(e) from e


class Atendido(BaseModel):
    nota: str = Field(min_length=3, max_length=500)


@app.post("/api/bandeja/{mensaje_id}/atendido")
def atendido(mensaje_id: str, d: Atendido, u: Aprobador) -> dict:
    try:
        return servicio.marcar_atendido(mensaje_id, d.nota, u["usuario"], u["tenant_id"])
    except ValueError as e:
        raise _error(e) from e


# ------------------------------- aceptación y agenda ---------------------------------------

@app.get("/api/agenda")
def agenda(u: Usuario) -> dict:
    t = u["tenant_id"]
    por_confirmar = []
    for c in registro.listar(t, "aceptada"):
        hilo = servicio.estado_hilo(c["agenda_thread"], "agenda") if c.get("agenda_thread") else {"valores": {}}
        v = hilo["valores"]
        por_confirmar.append({**c, "fecha_propuesta": v.get("fecha"), "nota_fecha": v.get("nota_fecha"), "tecnico_propuesto": v.get("tecnico")})
    return {"por_confirmar": por_confirmar, "agendadas": registro.listar(t, "agendada"), "tecnicos": catalogo.tecnicos(t)}


class Aceptacion(BaseModel):
    texto: str = Field(min_length=5)


@app.post("/api/aceptaciones")
def aceptacion(d: Aceptacion, u: Aprobador) -> dict:
    return servicio.procesar_aceptacion(d.texto, u["tenant_id"])


class Confirmar(BaseModel):
    aprobado: bool
    fecha: date | None = None
    tecnico: str | None = None


@app.post("/api/cotizaciones/{numero}/agenda")
def confirmar(numero: str, d: Confirmar, u: Aprobador) -> dict:
    tec = next((({k: x[k] for k in ("codigo", "nombre", "correo", "zona")}) for x in catalogo.tecnicos(u["tenant_id"])
                if x["codigo"] == d.tecnico), None)
    try:
        return servicio.confirmar_agenda(numero, d.aprobado, u["usuario"], u["tenant_id"], d.fecha, tec)
    except ValueError as e:
        raise _error(e) from e


# ------------------------------- catálogo --------------------------------------------------

@app.get("/api/catalogo")
def ver_catalogo(u: Usuario) -> dict:
    return cargar_catalogo(u["tenant_id"])


class CambioTarifa(BaseModel):
    precio: Decimal = Field(gt=0)
    costo: Decimal | None = Field(default=None, gt=0)
    motivo: str = Field(min_length=5)


@app.put("/api/catalogo/tarifas/{tarifa_id}")
def cambiar_tarifa(tarifa_id: str, d: CambioTarifa, u: Admin) -> dict:
    try:
        return catalogo.actualizar_tarifa(u["tenant_id"], tarifa_id, d.precio, u["usuario"], d.motivo, d.costo)
    except ValueError as e:
        raise _error(e) from e


@app.get("/api/catalogo/historial")
def historial(u: Usuario) -> list[dict]:
    return catalogo.historial(u["tenant_id"])


# ------------------------------- reportes y calidad ----------------------------------------

@app.get("/api/reportes")
def ver_reportes(u: Usuario, desde: str | None = None, hasta: str | None = None,
                 agrupar: Literal["dia", "semana", "mes"] = "dia") -> dict:
    return reportes.generar(u["tenant_id"], desde, hasta, agrupar)


@app.get("/api/reportes/excel")
def reportes_excel(u: Usuario, desde: str | None = None, hasta: str | None = None,
                   agrupar: Literal["dia", "semana", "mes"] = "dia") -> Response:
    datos = reportes.excel(reportes.generar(u["tenant_id"], desde, hasta, agrupar))
    return Response(datos, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="reporte_cotizaciones_{date.today()}.xlsx"'})


@app.get("/api/eventos")
def eventos(u: Usuario, limite: Annotated[int, Query(le=1000)] = 200) -> list[dict]:
    return registro.eventos(u["tenant_id"], limite=limite)


@app.get("/api/calidad")
def calidad(u: Usuario) -> dict:
    carpeta = config.RAIZ / "evals" / "resultados"
    archivos = sorted((p for p in carpeta.glob("v*.json")), key=lambda p: p.stat().st_mtime)
    if not archivos:
        return {}
    ultimo = json.loads(archivos[-1].read_text(encoding="utf-8"))
    return {"version": archivos[-1].stem, **{k: ultimo.get(k) for k in ("casos", "composicion", "metricas", "nodos", "comparacion")}}


@app.get("/api/usuarios")
def ver_usuarios(u: Admin) -> list[dict]:
    return usuarios.listar(u["tenant_id"])


class NuevoUsuario(BaseModel):
    usuario: str = Field(min_length=3)
    nombre: str = ""
    rol: Literal["vendedor", "aprobador", "administrador"]
    clave: str = Field(min_length=8)


@app.post("/api/usuarios")
def crear_usuario(d: NuevoUsuario, u: Admin) -> dict:
    usuarios.crear(u["tenant_id"], d.usuario, d.rol, d.clave, d.nombre)
    return {"ok": True}


# ------------------------------- interfaz compilada ----------------------------------------

_web = config.RAIZ / "web" / "dist"
if _web.exists():
    app.mount("/assets", StaticFiles(directory=_web / "assets"), name="assets")

    @app.get("/{ruta:path}", include_in_schema=False)
    def interfaz(ruta: str) -> FileResponse:
        """Sirve la interfaz React; cualquier ruta que no sea /api devuelve index.html (navegación del lado del cliente)."""
        if ruta.startswith("api/"):
            raise HTTPException(404, "No existe")
        archivo = (_web / ruta).resolve()
        if ruta and archivo.is_file() and _web.resolve() in archivo.parents:
            return FileResponse(archivo)
        return FileResponse(_web / "index.html")
