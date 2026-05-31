"""
Schemas Pydantic para Pagos.
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator

from app.models.pago import MetodoPago, EstadoPago


class PagoCreate(BaseModel):
    prestamo_id: int
    cuota_id: Optional[int] = None
    monto_pagado: Decimal
    fecha_pago: datetime
    metodo_pago: MetodoPago = MetodoPago.EFECTIVO
    referencia: Optional[str] = None
    banco: Optional[str] = None
    observaciones: Optional[str] = None

    @field_validator("monto_pagado")
    @classmethod
    def monto_positivo(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("El monto pagado debe ser mayor a 0")
        return v


class PagoOut(BaseModel):
    id: int
    prestamo_id: int
    cuota_id: Optional[int] = None
    monto_pagado: Decimal
    fecha_pago: datetime
    metodo_pago: MetodoPago
    estado: EstadoPago
    referencia: Optional[str] = None
    banco: Optional[str] = None
    observaciones: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PagoPaginated(BaseModel):
    items: list[PagoOut]
    total: int
    page: int
    per_page: int
    pages: int
