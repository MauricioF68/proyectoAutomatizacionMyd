"""API HTTP de MYD: una ventanilla delgada sobre servicio.py para la interfaz React.

No contiene lógica de negocio: cada ruta valida el usuario y su rol, toma el tenant del token y delega en
servicio.py (flujos), registro.py (lecturas) o reportes.py (indicadores). El grafo, los precios y la política
siguen siendo los mismos que usan Streamlit, MCP y los agentes.

Ejecutar:  make api   (equivale a: python -m uvicorn myd.api.main:app --app-dir src --env-file .env --port 8000)
"""
from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .. import config, registro, reportes, servicio
from ..pricing import cargar_catalogo
from . import auth

app = FastAPI(title="MYD Cotizador API", version="1.0",
              description="API de la interfaz web. Toda acción pasa por servicio.py; el tenant sale del token.")

ORIGENES = [o.strip() for o in os.getenv("MYD_API_ORIGENES", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ORIGENES, allow_methods=["*"], allow_headers=["*"])

_bearer = HTTPBearer(auto_error=False)


@app.exception_handler(ValueError)
def _valor_invalido(_: Request, e: ValueError) -> JSONResponse:
    # Los ValueError de servicio/registro son reglas de negocio (estado inválido, no existe): 409 con el mensaje.
    return JSONResponse(status_code=409, content={"detail": str(e)})


# ---- Autenticación y roles -----------------------------------------------------------------

def usuario_actual(cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> dict:
    if cred is None:
        raise HTTPException(401, "Falta el token de acceso")
    try:
        return auth.leer_token(cred.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Token inválido o vencido") from None


def requiere(rol: str):
    def _dep(u: Annotated[dict, Depends(usuario_actual)]) -> dict:
        if not auth.tiene_rol(u, rol):
            raise HTTPException(403, f"Esta acción requiere el rol '{rol}'")
        return u
    return _dep


Usuario = Annotated[dict, Depends(usuario_actual)]
Vendedor = Annotated[dict, Depends(requiere("vendedor"))]
Aprobador = Annotated[dict, Depends(requiere("aprobador"))]


class Login(BaseModel):
    usuario: str
    clave: str


@app.post("/api/login")
def login(datos: Login) -> dict:
    u = auth.verificar(datos.usuario, datos.clave)
    if u is None:
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    registro.registrar_evento(u["tenant_id"], None, "inicio_sesion", actor=u["usuario"])
    return {"token": auth.emitir_token(u), "usuario": u}


@app.get("/api/yo")
def yo(u: Usuario) -> dict:
    return u


# ---- Lecturas --------------------------------------------------------------------------------

def _publica(c: dict) -> dict:
    """Quita del listado lo que la interfaz no necesita (rutas internas del servidor)."""
    return {k: v for k, v in c.items() if k not in ("pdf", "ics", "thread_id", "agenda_thread", "clave")} | {
        "tiene_pdf": bool(c.get("pdf"))}


@app.get("/api/catalogo")
def catalogo(_: Usuario) -> dict:
    return cargar_catalogo()


@app.get("/api/cotizaciones")
def cotizaciones(u: Usuario, estado: str | None = None) -> list[dict]:
    return [_publica(c) for c in registro.listar(u["tenant_id"], estado)]


@app.get("/api/cotizaciones/{numero}")
def cotizacion(numero: str, u: Usuario) -> dict:
    c = registro.obtener(u["tenant_id"], numero)
    if c is None:
        raise HTTPException(404, f"No existe la cotización {numero}")
    return _publica(c) | {"eventos": registro.eventos(u["tenant_id"], numero)}


@app.get("/api/cotizaciones/{numero}/pdf")
def pdf(numero: str, u: Usuario) -> FileResponse:
    c = registro.obtener(u["tenant_id"], numero)
    ruta = Path(c["pdf"]) if c and c.get("pdf") else None
    if ruta is None or not ruta.exists():
        raise HTTPException(404, "La cotización aún no tiene PDF")
    return FileResponse(ruta, media_type="application/pdf", filename=ruta.name)


@app.get("/api/pendientes")
def pendientes(u: Usuario) -> list[dict]:
    return [_publica(c) for c in servicio.pendientes(u["tenant_id"])]


@app.get("/api/agenda")
def agenda(u: Usuario) -> list[dict]:
    """Cotizaciones aceptadas (por confirmar) y agendadas, con la fecha propuesta o confirmada."""
    salida = []
    for c in registro.listar(u["tenant_id"]):
        if c["estado"] not in ("aceptada", "agendada") or not c.get("agenda_thread"):
            continue
        vals = servicio.estado_hilo(c["agenda_thread"], "agenda")["valores"]
        fecha = (vals.get("confirmacion") or {}).get("fecha") or vals.get("fecha")
        salida.append(_publica(c) | {"fecha_visita": fecha, "nota_fecha": vals.get("nota_fecha", "")})
    return salida


@app.get("/api/eventos")
def eventos(u: Usuario, numero: str | None = None, limite: int = Query(200, le=1000)) -> list[dict]:
    return registro.eventos(u["tenant_id"], numero, limite)


@app.get("/api/calidad")
def calidad(_: Usuario) -> list[dict]:
    ruta = config.RAIZ / "evals" / "resultados"
    return [{"version": a.stem, **json.loads(a.read_text(encoding="utf-8"))} for a in sorted(ruta.glob("*.json"))]


# ---- Acciones (todas pasan por servicio.py) ---------------------------------------------------

class Solicitud(BaseModel):
    texto: str = Field(min_length=10, max_length=5000)
    canal: Literal["correo", "whatsapp", "web"] = "web"


@app.post("/api/solicitudes")
def nueva_solicitud(datos: Solicitud, u: Vendedor) -> dict:
    r = servicio.procesar_solicitud(datos.texto, datos.canal, u["tenant_id"])
    return {k: v for k, v in r.items() if k not in ("pdf", "thread_id")}


class Revision(BaseModel):
    aprobado: bool
    feedback: str = ""
    precios: dict[str, Decimal] = Field(default_factory=dict, description="id de paquete -> nuevo precio de venta")


@app.post("/api/cotizaciones/{numero}/revision")
def revisar(numero: str, datos: Revision, u: Aprobador) -> dict:
    # El aprobador es el usuario autenticado, no un texto que escribe el cliente de la API (invariante 3).
    r = servicio.revisar_cotizacion(numero, {"aprobado": datos.aprobado, "aprobador": u["usuario"],
                                             "feedback": datos.feedback, "precios": datos.precios}, u["tenant_id"])
    return {k: v for k, v in r.items() if k not in ("pdf", "thread_id")}


class Aceptacion(BaseModel):
    texto: str = Field(min_length=5, max_length=5000)


@app.post("/api/aceptaciones")
def aceptacion(datos: Aceptacion, u: Vendedor) -> dict:
    return servicio.procesar_aceptacion(datos.texto, u["tenant_id"])


class Agenda(BaseModel):
    aprobado: bool
    fecha: date | None = None


@app.post("/api/cotizaciones/{numero}/agenda")
def confirmar(numero: str, datos: Agenda, u: Aprobador) -> dict:
    r = servicio.confirmar_agenda(numero, datos.aprobado, u["usuario"], u["tenant_id"], datos.fecha)
    return {k: v for k, v in r.items() if k != "ics"}


# ---- Reportería ------------------------------------------------------------------------------

@app.get("/api/reportes/resumen")
def reporte(u: Aprobador, desde: date | None = None, hasta: date | None = None) -> dict:
    return reportes.resumen(u["tenant_id"], desde and desde.isoformat(), hasta and hasta.isoformat())


@app.get("/api/reportes/cotizaciones.csv")
def reporte_csv(u: Aprobador, desde: date | None = None, hasta: date | None = None) -> Response:
    texto = reportes.exportar_csv(u["tenant_id"], desde and desde.isoformat(), hasta and hasta.isoformat())
    return Response("﻿" + texto, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="cotizaciones.csv"'})


@app.get("/api/salud")
def salud() -> dict:
    return {"ok": True, "modelo": config.MODELO}
