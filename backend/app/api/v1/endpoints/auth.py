"""
Endpoints de autenticación: login, registro, refresh, perfil.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_active_user
from app.core.security import (
    create_access_token, create_refresh_token,
    decode_token, hash_password, verify_password,
)
from app.models.usuario import EstadoUsuario, RolUsuario, Usuario
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse, ChangePasswordRequest
from app.schemas.usuario import UsuarioCreate, UsuarioOut

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=TokenResponse, summary="Iniciar sesión")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """Autentica un usuario y retorna tokens JWT."""
    user = db.query(Usuario).filter(Usuario.email == data.email).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    if not user.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta inactiva. Contacta al administrador.",
        )

    if user.estado == EstadoUsuario.PENDIENTE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta pendiente de aprobación",
        )

    return TokenResponse(
        access_token=create_access_token(subject=user.id, role=user.rol.value),
        refresh_token=create_refresh_token(subject=user.id),
    )


@router.post("/register", response_model=UsuarioOut, status_code=201, summary="Registrarse como cliente")
def register(data: UsuarioCreate, db: Session = Depends(get_db)):
    """Registro público de nuevos clientes. Estado inicial: PENDIENTE."""
    # Verificar email único
    if db.query(Usuario).filter(Usuario.email == data.email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El email ya está registrado",
        )

    # Verificar cédula única si se proporcionó
    if data.cedula and db.query(Usuario).filter(Usuario.cedula == data.cedula).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La cédula ya está registrada",
        )

    user = Usuario(
        nombres=data.nombres,
        apellidos=data.apellidos,
        cedula=data.cedula,
        telefono=data.telefono,
        direccion=data.direccion,
        email=data.email,
        password_hash=hash_password(data.password),
        rol=RolUsuario.CLIENTE,
        estado=EstadoUsuario.PENDIENTE,
        activo=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/refresh", response_model=TokenResponse, summary="Renovar access token")
def refresh_token(data: RefreshRequest, db: Session = Depends(get_db)):
    """Genera un nuevo access token usando el refresh token."""
    payload = decode_token(data.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token inválido o expirado",
        )

    user = db.query(Usuario).filter(
        Usuario.id == int(payload["sub"]),
        Usuario.activo == True,
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no encontrado",
        )

    return TokenResponse(
        access_token=create_access_token(subject=user.id, role=user.rol.value),
        refresh_token=create_refresh_token(subject=user.id),
    )


@router.get("/me", response_model=UsuarioOut, summary="Perfil del usuario actual")
def get_me(current_user: Usuario = Depends(get_current_active_user)):
    """Retorna los datos del usuario autenticado."""
    return current_user


@router.put("/me/password", summary="Cambiar contraseña")
def change_password(
    data: ChangePasswordRequest,
    current_user: Usuario = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Cambia la contraseña del usuario autenticado."""
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Contraseña actual incorrecta",
        )

    if len(data.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La nueva contraseña debe tener al menos 6 caracteres",
        )

    current_user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"message": "Contraseña actualizada exitosamente"}
