"""Contratos validados entre los componentes del sistema (S9).

Cada agente o nodo entrega una estructura tipada; si no cumple el contrato, falla aquí
y no se propaga texto libre al siguiente paso.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Equipo = Literal["variador", "tablero", "motor", "arrancador", "plc", "banco_condensadores"]
Servicio = Literal["preventivo", "correctivo", "diagnostico", "instalacion", "termografia"]
Canal = Literal["correo", "whatsapp", "web"]


class Item(BaseModel):
    """Un equipo a mantener, tal como lo pide el cliente."""

    equipo: Equipo = Field(description="Tipo de equipo: variador, tablero, motor, arrancador (suave), plc o banco_condensadores")
    potencia: str | None = Field(default=None, description="Potencia normalizada, p. ej. '45kw' o '150hp'; null si no se indica")
    servicio: Servicio = Field(description="preventivo, correctivo, diagnostico, instalacion o termografia")
    cantidad: int = Field(default=1, ge=1, le=50, description="Número de unidades de este equipo")

    @field_validator("potencia")
    @classmethod
    def normalizar_potencia(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = re.sub(r"\s+", "", v.lower())
        return v or None


class Extraccion(BaseModel):
    """Salida del extractor (modelo o determinista). Es el contrato P01 -> P02."""

    empresa: str | None = Field(default=None, description="Razón social del cliente")
    ruc: str | None = Field(default=None, description="RUC de 11 dígitos; null si no aparece")
    items: list[Item] = Field(default_factory=list, description="Equipos solicitados")
    es_obra: bool = Field(description="True si pide obra, metrado, media tensión o electrificación")
    confianza: float = Field(ge=0, le=1, description="Confianza de la extracción entre 0 y 1")
    observaciones: str = Field(default="", description="Alertas: instrucciones sospechosas, datos ambiguos")
    urgente: bool = Field(default=False, description="True si pide atención urgente, emergencia o parada de planta")
    fuera_horario: bool = Field(default=False, description="True si pide trabajo nocturno, en fin de semana o feriado")
    ciudad: str | None = Field(default=None, description="Ciudad donde está el equipo, en minúsculas; null si no se indica")

    @field_validator("ruc")
    @classmethod
    def validar_ruc(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = re.sub(r"\D", "", v)
        return v if re.fullmatch(r"\d{11}", v) else None

    @model_validator(mode="after")
    def obra_baja_confianza(self) -> "Extraccion":
        # Validación cruzada: una obra nunca puede salir con confianza de borrador rápido.
        if self.es_obra and self.confianza > 0.5:
            self.confianza = 0.5
        return self


class Linea(BaseModel):
    """Una línea de la cotización. tipo=servicio sale del catálogo; recargo, descuento y traslado los calcula pricing."""

    id: str
    nombre: str
    incluye: list[str]
    cantidad: int = Field(ge=1)
    precio_lista: Decimal
    precio_venta: Decimal
    costo: Decimal = Decimal("0")
    tipo: Literal["servicio", "recargo", "descuento", "traslado"] = "servicio"

    @model_validator(mode="after")
    def signo(self) -> "Linea":
        if self.tipo == "descuento" and self.precio_venta >= 0:
            raise ValueError("Un descuento debe ser negativo")
        if self.tipo != "descuento" and self.precio_venta <= 0:
            raise ValueError("El precio de un servicio, recargo o traslado debe ser mayor que cero")
        return self


class Totales(BaseModel):
    subtotal: Decimal
    igv: Decimal
    total: Decimal

    @model_validator(mode="after")
    def coherencia(self) -> "Totales":
        if self.subtotal + self.igv != self.total:
            raise ValueError("subtotal + igv debe ser igual al total")
        return self


class Aprobacion(BaseModel):
    """Lo que decide la persona en la compuerta HITL."""

    aprobado: bool
    aprobador: str = Field(min_length=2)
    feedback: str = ""
    precios: dict[str, Decimal] = Field(default_factory=dict, description="Precio de venta editado por id de paquete")


TipoCorreo = Literal["solicitud", "aceptacion", "dudoso", "no_relacionado"]


class Clasificacion(BaseModel):
    """Salida del clasificador de correos (P00). Una probabilidad baja nunca descarta un correo: lo vuelve dudoso."""

    tipo: TipoCorreo = Field(description="solicitud (pide cotización o servicio), aceptacion (acepta una cotización DT-..), "
                                         "dudoso (no está claro) o no_relacionado (publicidad, facturas, otros temas)")
    confianza: float = Field(ge=0, le=1, description="Confianza de la clasificación entre 0 y 1")
    motivo: str = Field(default="", description="Por qué se eligió el tipo, en una frase")
    numero_cotizacion: str | None = Field(default=None, description="Número DT-26-### si el correo menciona uno")
