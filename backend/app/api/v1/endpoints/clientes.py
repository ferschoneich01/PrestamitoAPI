"""
Endpoints de gestión de clientes (Admin only).
"""
from typing import Optional
import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_admin, get_current_active_user
from app.core.security import hash_password
from app.models.usuario import EstadoUsuario, RolUsuario, Usuario
from app.schemas.usuario import (
    UsuarioCreateAdmin, UsuarioOut, UsuarioPaginated, UsuarioUpdate,
)

router = APIRouter(prefix="/clientes", tags=["Clientes"])


@router.get("", response_model=UsuarioPaginated, summary="Listar clientes")
def list_clientes(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Buscar por nombre, email o cédula"),
    estado: Optional[EstadoUsuario] = None,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Lista todos los clientes con paginación y filtros."""
    query = db.query(Usuario).filter(Usuario.rol == RolUsuario.CLIENTE)

    if search:
        term = f"%{search}%"
        query = query.filter(
            (Usuario.nombres.ilike(term))
            | (Usuario.apellidos.ilike(term))
            | (Usuario.email.ilike(term))
            | (Usuario.cedula.ilike(term))
        )

    if estado:
        query = query.filter(Usuario.estado == estado)

    total = query.count()
    pages = math.ceil(total / per_page) if total > 0 else 1
    items = query.order_by(Usuario.fecha_registro.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return UsuarioPaginated(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.post("", response_model=UsuarioOut, status_code=201, summary="Crear cliente")
def create_cliente(
    data: UsuarioCreateAdmin,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin crea un nuevo cliente/usuario."""
    if db.query(Usuario).filter(Usuario.email == data.email).first():
        raise HTTPException(status_code=409, detail="Email ya registrado")

    if data.cedula and db.query(Usuario).filter(Usuario.cedula == data.cedula).first():
        raise HTTPException(status_code=409, detail="Cédula ya registrada")

    user = Usuario(
        nombres=data.nombres,
        apellidos=data.apellidos,
        cedula=data.cedula,
        telefono=data.telefono,
        direccion=data.direccion,
        email=data.email,
        password_hash=hash_password(data.password),
        rol=data.rol,
        estado=data.estado,
        activo=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/{cliente_id}", response_model=UsuarioOut, summary="Obtener cliente")
def get_cliente(
    cliente_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Obtiene un cliente por ID. Admin ve cualquiera; cliente ve solo su perfil."""
    if current.rol != RolUsuario.ADMIN and current.id != cliente_id:
        raise HTTPException(status_code=403, detail="Acceso denegado")

    user = db.query(Usuario).filter(
        Usuario.id == cliente_id,
        Usuario.rol == RolUsuario.CLIENTE,
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    return user


@router.put("/{cliente_id}", response_model=UsuarioOut, summary="Actualizar cliente")
def update_cliente(
    cliente_id: int,
    data: UsuarioUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin actualiza datos de un cliente."""
    user = db.query(Usuario).filter(Usuario.id == cliente_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user


@router.delete("/{cliente_id}", status_code=204, summary="Desactivar cliente")
def delete_cliente(
    cliente_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Desactiva un cliente (soft delete)."""
    user = db.query(Usuario).filter(Usuario.id == cliente_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    user.activo = False
    db.commit()


@router.post("/{cliente_id}/aprobar", response_model=UsuarioOut, summary="Aprobar cliente")
def aprobar_cliente(
    cliente_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Aprueba un cliente pendiente."""
    user = db.query(Usuario).filter(
        Usuario.id == cliente_id,
        Usuario.estado == EstadoUsuario.PENDIENTE,
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="Cliente pendiente no encontrado")

    user.estado = EstadoUsuario.ACTIVO
    db.commit()
    db.refresh(user)
    return user
