"""
Schemas Pydantic para Cuotas.
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.cuota import EstadoCuota


class CuotaOut(BaseModel):
    id: int
    prestamo_id: int
    numero_cuota: int
    fecha_vencimiento: datetime
    monto: Decimal
    monto_pagado: Decimal = Decimal("0.00")
    estado: EstadoCuota
    fecha_pago: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CuotaUpdate(BaseModel):
    estado: Optional[EstadoCuota] = None
    fecha_pago: Optional[datetime] = None


class CuotaDesglose(BaseModel):
    """Desglose financiero de una cuota: capital, interés, saldo abonado y pendiente."""
    cuota_id: int
    numero_cuota: int
    monto_total: Decimal
    capital: Decimal
    interes: Decimal
    monto_pagado: Decimal
    pendiente: Decimal
    estado: EstadoCuota

