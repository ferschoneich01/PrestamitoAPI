"""
Schemas Pydantic para Usuarios / Clientes.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, field_validator

from app.models.usuario import EstadoUsuario, RolUsuario


# ─────────────────────────────────────────────
# Base compartida
# ─────────────────────────────────────────────

class UsuarioBase(BaseModel):
    nombres: str
    apellidos: str
    cedula: Optional[str] = None
    telefono: Optional[str] = None
    direccion: Optional[str] = None
    email: EmailStr


# ─────────────────────────────────────────────
# Creación (registro)
# ─────────────────────────────────────────────

class UsuarioCreate(UsuarioBase):
    password: str

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres")
        return v


class UsuarioCreateAdmin(UsuarioBase):
    """Admin crea usuarios con rol y estado específico."""
    password: str
    rol: RolUsuario = RolUsuario.CLIENTE
    estado: EstadoUsuario = EstadoUsuario.ACTIVO

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres")
        return v


# ─────────────────────────────────────────────
# Actualización
# ─────────────────────────────────────────────

class UsuarioUpdate(BaseModel):
    nombres: Optional[str] = None
    apellidos: Optional[str] = None
    cedula: Optional[str] = None
    telefono: Optional[str] = None
    direccion: Optional[str] = None
    email: Optional[EmailStr] = None
    estado: Optional[EstadoUsuario] = None
    activo: Optional[bool] = None


# ─────────────────────────────────────────────
# Respuesta
# ─────────────────────────────────────────────

class UsuarioOut(UsuarioBase):
    id: int
    rol: RolUsuario
    estado: EstadoUsuario
    activo: bool
    fecha_registro: datetime

    model_config = {"from_attributes": True}


class UsuarioOutBrief(BaseModel):
    """Versión resumida para embeds en otros recursos."""
    id: int
    nombre_completo: str
    email: str
    cedula: Optional[str] = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# Paginación
# ─────────────────────────────────────────────

class UsuarioPaginated(BaseModel):
    items: list[UsuarioOut]
    total: int
    page: int
    per_page: int
    pages: int
