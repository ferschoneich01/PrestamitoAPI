"""
Modelo de Usuario: incluye clientes y administradores.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Integer, String, Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class RolUsuario(str, enum.Enum):
    ADMIN = "admin"
    CLIENTE = "cliente"


class EstadoUsuario(str, enum.Enum):
    ACTIVO = "activo"
    INACTIVO = "inactivo"
    PENDIENTE = "pendiente"  # Pendiente de aprobación por admin


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)

    # Datos personales
    nombres = Column(String(100), nullable=False)
    apellidos = Column(String(100), nullable=False)
    cedula = Column(String(20), unique=True, nullable=True, index=True)
    telefono = Column(String(20), nullable=True)
    direccion = Column(Text, nullable=True)
    email = Column(String(150), unique=True, nullable=False, index=True)

    # Autenticación
    password_hash = Column(String(255), nullable=False)

    # Rol y estado
    rol = Column(Enum(RolUsuario), nullable=False, default=RolUsuario.CLIENTE)
    estado = Column(Enum(EstadoUsuario), nullable=False, default=EstadoUsuario.PENDIENTE)
    activo = Column(Boolean, default=True, nullable=False)

    # Timestamps
    fecha_registro = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relaciones
    prestamos = relationship(
        "Prestamo",
        back_populates="cliente",
        foreign_keys="Prestamo.cliente_id",
        lazy="dynamic",
    )
    prestamos_creados = relationship(
        "Prestamo",
        back_populates="creado_por",
        foreign_keys="Prestamo.creado_por_id",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return f"<Usuario id={self.id} email={self.email} rol={self.rol}>"

    @property
    def nombre_completo(self) -> str:
        return f"{self.nombres} {self.apellidos}"
