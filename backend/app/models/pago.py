"""
Modelo de Pago: registro de cada pago realizado.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class MetodoPago(str, enum.Enum):
    EFECTIVO = "efectivo"
    TRANSFERENCIA = "transferencia"
    DEPOSITO = "deposito"
    OTRO = "otro"


class EstadoPago(str, enum.Enum):
    PENDIENTE = "pendiente"
    APROBADO = "aprobado"
    RECHAZADO = "rechazado"


class Pago(Base):
    __tablename__ = "pagos"

    id = Column(Integer, primary_key=True, index=True)

    # Relaciones
    prestamo_id = Column(
        Integer, ForeignKey("prestamos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cuota_id = Column(
        Integer, ForeignKey("cuotas.id", ondelete="SET NULL"), nullable=True, index=True
    )
    registrado_por_id = Column(
        Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )

    # Datos del pago
    monto_pagado = Column(Numeric(12, 2), nullable=False)
    fecha_pago = Column(DateTime(timezone=True), nullable=False, index=True)
    metodo_pago = Column(
        Enum(MetodoPago), nullable=False, default=MetodoPago.EFECTIVO
    )
    estado = Column(
        Enum(EstadoPago), nullable=False, default=EstadoPago.APROBADO
    )
    referencia = Column(String(100), nullable=True)  # Nro de transferencia / recibo
    banco = Column(String(100), nullable=True)  # Banco del depósito/transferencia
    observaciones = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relaciones ORM
    prestamo = relationship("Prestamo", back_populates="pagos")
    cuota = relationship("Cuota", back_populates="pagos")
    registrado_por = relationship("Usuario", foreign_keys=[registrado_por_id])

    def __repr__(self) -> str:
        return (
            f"<Pago id={self.id} prestamo_id={self.prestamo_id} "
            f"monto={self.monto_pagado}>"
        )
