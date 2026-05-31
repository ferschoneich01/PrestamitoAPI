"""
Modelo de Préstamo: núcleo financiero del sistema.
"""
import enum
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Column, DateTime, Enum, ForeignKey, Integer,
    Numeric, String, Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class EstadoPrestamo(str, enum.Enum):
    ACTIVO = "activo"
    PAGADO = "pagado"
    ATRASADO = "atrasado"
    CANCELADO = "cancelado"


class TipoInteres(str, enum.Enum):
    MENSUAL = "mensual"
    SEMANAL = "semanal"


class Prestamo(Base):
    __tablename__ = "prestamos"

    id = Column(Integer, primary_key=True, index=True)

    # Relaciones
    cliente_id = Column(
        Integer, ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    creado_por_id = Column(
        Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )

    # Montos
    monto = Column(Numeric(12, 2), nullable=False)
    interes_porcentaje = Column(Numeric(5, 2), nullable=False)
    interes_tipo = Column(Enum(TipoInteres), nullable=False, default=TipoInteres.MENSUAL)
    total_pagar = Column(Numeric(12, 2), nullable=True)
    ganancia_esperada = Column(Numeric(12, 2), nullable=True)
    cantidad_cuotas = Column(Integer, nullable=False)
    monto_cuota = Column(Numeric(12, 2), nullable=True)

    # Fechas
    fecha_inicio = Column(DateTime(timezone=True), nullable=False)
    fecha_fin = Column(DateTime(timezone=True), nullable=True)

    # Estado
    estado = Column(
        Enum(EstadoPrestamo),
        nullable=False,
        default=EstadoPrestamo.ACTIVO,
        index=True,
    )
    observaciones = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relaciones ORM
    cliente = relationship(
        "Usuario",
        back_populates="prestamos",
        foreign_keys=[cliente_id],
    )
    creado_por = relationship(
        "Usuario",
        back_populates="prestamos_creados",
        foreign_keys=[creado_por_id],
    )
    cuotas = relationship(
        "Cuota",
        back_populates="prestamo",
        cascade="all, delete-orphan",
        order_by="Cuota.numero_cuota",
    )
    pagos = relationship(
        "Pago",
        back_populates="prestamo",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<Prestamo id={self.id} cliente_id={self.cliente_id} "
            f"monto={self.monto} estado={self.estado}>"
        )
