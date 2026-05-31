"""
Modelo de Cuota: cada cuota generada automáticamente al crear un préstamo.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Enum, ForeignKey, Integer, Numeric,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class EstadoCuota(str, enum.Enum):
    PENDIENTE = "pendiente"
    PAGADA = "pagada"
    VENCIDA = "vencida"
    parcial = "parcial"


class Cuota(Base):
    __tablename__ = "cuotas"

    id = Column(Integer, primary_key=True, index=True)

    # Relaciones
    prestamo_id = Column(
        Integer, ForeignKey("prestamos.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Datos de la cuota
    numero_cuota = Column(Integer, nullable=False)
    fecha_vencimiento = Column(DateTime(timezone=True), nullable=False, index=True)
    monto = Column(Numeric(12, 2), nullable=False)
    monto_pagado = Column(Numeric(12, 2), nullable=False, default=0)  # Acumulado de pagos parciales
    estado = Column(
        Enum(EstadoCuota),
        nullable=False,
        default=EstadoCuota.PENDIENTE,
        index=True,
    )
    fecha_pago = Column(DateTime(timezone=True), nullable=True)

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relaciones ORM
    prestamo = relationship("Prestamo", back_populates="cuotas")
    pagos = relationship("Pago", back_populates="cuota")

    def __repr__(self) -> str:
        return (
            f"<Cuota id={self.id} prestamo_id={self.prestamo_id} "
            f"num={self.numero_cuota} estado={self.estado}>"
        )
