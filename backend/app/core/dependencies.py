"""
Dependencias reutilizables de FastAPI:
- Sesión de base de datos
- Usuario autenticado
- Verificación de roles
"""
from typing import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import SessionLocal
from app.models.usuario import Usuario, RolUsuario

# Esquema de autenticación Bearer
bearer_scheme = HTTPBearer(auto_error=False)


# ─────────────────────────────────────────────
# Base de datos
# ─────────────────────────────────────────────

def get_db() -> Generator:
    """Provee una sesión de base de datos por request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─────────────────────────────────────────────
# Autenticación
# ─────────────────────────────────────────────

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Usuario:
    """
    Extrae y valida el JWT del header Authorization.
    Retorna el usuario autenticado o lanza 401.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No autenticado o token inválido",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not credentials:
        raise credentials_exception

    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise credentials_exception

    user_id = payload.get("sub")
    if not user_id:
        raise credentials_exception

    user = db.query(Usuario).filter(
        Usuario.id == int(user_id),
        Usuario.activo == True,
    ).first()

    if not user:
        raise credentials_exception

    return user


def get_current_active_user(
    current_user: Usuario = Depends(get_current_user),
) -> Usuario:
    """Verifica que el usuario esté activo."""
    if not current_user.activo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuario inactivo",
        )
    return current_user


def require_admin(
    current_user: Usuario = Depends(get_current_active_user),
) -> Usuario:
    """Solo permite acceso a usuarios con rol ADMIN."""
    if current_user.rol != RolUsuario.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requieren permisos de administrador",
        )
    return current_user


def require_cliente(
    current_user: Usuario = Depends(get_current_active_user),
) -> Usuario:
    """Solo permite acceso a usuarios con rol CLIENTE."""
    if current_user.rol != RolUsuario.CLIENTE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso solo para clientes",
        )
    return current_user
