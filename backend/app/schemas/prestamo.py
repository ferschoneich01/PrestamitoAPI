"""
Schemas Pydantic para Préstamos.
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator

from app.models.prestamo import EstadoPrestamo, TipoInteres
from app.schemas.usuario import UsuarioOutBrief


# ─────────────────────────────────────────────
# Creación
# ─────────────────────────────────────────────

class PrestamoCreate(BaseModel):
    cliente_id: int
    monto: Decimal
    interes_porcentaje: Decimal
    interes_tipo: TipoInteres = TipoInteres.MENSUAL
    cantidad_cuotas: int
    fecha_inicio: datetime
    observaciones: Optional[str] = None

    @field_validator("monto")
    @classmethod
    def monto_positivo(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("El monto debe ser mayor a 0")
        return v

    @field_validator("interes_porcentaje")
    @classmethod
    def interes_valido(cls, v: Decimal) -> Decimal:
        if v < 0 or v > 100:
            raise ValueError("El interés debe estar entre 0 y 100")
        return v

    @field_validator("cantidad_cuotas")
    @classmethod
    def cuotas_validas(cls, v: int) -> int:
        if v < 1 or v > 120:
            raise ValueError("La cantidad de cuotas debe estar entre 1 y 120")
        return v


# ─────────────────────────────────────────────
# Actualización
# ─────────────────────────────────────────────

class PrestamoUpdate(BaseModel):
    estado: Optional[EstadoPrestamo] = None
    observaciones: Optional[str] = None


# ─────────────────────────────────────────────
# Respuesta
# ─────────────────────────────────────────────

class PrestamoOut(BaseModel):
    id: int
    cliente_id: int
    cliente: Optional[UsuarioOutBrief] = None
    monto: Decimal
    interes_porcentaje: Decimal
    interes_tipo: TipoInteres
    total_pagar: Optional[Decimal] = None
    ganancia_esperada: Optional[Decimal] = None
    cantidad_cuotas: int
    monto_cuota: Optional[Decimal] = None
    fecha_inicio: datetime
    fecha_fin: Optional[datetime] = None
    estado: EstadoPrestamo
    observaciones: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PrestamoPaginated(BaseModel):
    items: list[PrestamoOut]
    total: int
    page: int
    per_page: int
    pages: int


# ─────────────────────────────────────────────
# Cálculo previo (preview antes de crear)
# ─────────────────────────────────────────────

class PrestamoCalculoRequest(BaseModel):
    monto: Decimal
    interes_porcentaje: Decimal
    interes_tipo: TipoInteres
    cantidad_cuotas: int


class PrestamoCalculoResponse(BaseModel):
    total_pagar: Decimal
    ganancia_esperada: Decimal
    monto_cuota: Decimal
    dias_por_cuota: int


# ─────────────────────────────────────────────
# Liquidación Anticipada
# ─────────────────────────────────────────────

class PrestamoLiquidacionCalculoResponse(BaseModel):
    prestamo_id: int
    capital_pendiente: Decimal
    interes_acumulado: Decimal
    interes_condonado: Decimal
    total_a_liquidar: Decimal
    cuota_actual_numero: int
    dias_transcurridos: int
    dias_totales_periodo: int


class PrestamoLiquidarRequest(BaseModel):
    total_pagado: Decimal
    metodo_pago: str
    banco: Optional[str] = None
    referencia: Optional[str] = None
    observaciones: Optional[str] = None

    @field_validator("total_pagado")
    @classmethod
    def total_pagado_positivo(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("El total pagado debe ser mayor a 0")
        return v
