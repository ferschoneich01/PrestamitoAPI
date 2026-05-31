"""
Endpoints de gestión de préstamos.
"""
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_admin, get_current_active_user
from app.models.prestamo import EstadoPrestamo, Prestamo
from app.models.usuario import RolUsuario, Usuario
from app.schemas.prestamo import (
    PrestamoCalculoRequest, PrestamoCalculoResponse,
    PrestamoCreate, PrestamoOut, PrestamoPaginated, PrestamoUpdate,
    PrestamoLiquidacionCalculoResponse, PrestamoLiquidarRequest,
)
from app.schemas.pago import PagoOut
from app.services import prestamo_service

router = APIRouter(prefix="/prestamos", tags=["Préstamos"])


@router.post("/calcular", response_model=PrestamoCalculoResponse, summary="Calcular préstamo")
def calcular(
    data: PrestamoCalculoRequest,
    current: Usuario = Depends(get_current_active_user),
):
    """Calcula totales sin crear el préstamo (preview)."""
    return prestamo_service.calcular_prestamo(
        monto=data.monto,
        interes_porcentaje=data.interes_porcentaje,
        interes_tipo=data.interes_tipo,
        cantidad_cuotas=data.cantidad_cuotas,
    )


@router.get("", response_model=PrestamoPaginated, summary="Listar préstamos")
def list_prestamos(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    estado: Optional[EstadoPrestamo] = None,
    cliente_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """
    Lista préstamos con filtros.
    - Admin: ve todos
    - Cliente: ve solo los suyos
    """
    query = db.query(Prestamo)

    # Restricción por rol
    if current.rol == RolUsuario.CLIENTE:
        query = query.filter(Prestamo.cliente_id == current.id)
    elif cliente_id:
        query = query.filter(Prestamo.cliente_id == cliente_id)

    if estado:
        query = query.filter(Prestamo.estado == estado)

    total = query.count()
    pages = math.ceil(total / per_page) if total > 0 else 1
    items = query.order_by(Prestamo.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return PrestamoPaginated(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.post("", response_model=PrestamoOut, status_code=201, summary="Crear préstamo")
def create_prestamo(
    data: PrestamoCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin crea un nuevo préstamo y genera cuotas automáticamente."""
    return prestamo_service.crear_prestamo(db=db, data=data, admin=admin)


@router.get("/{prestamo_id}", response_model=PrestamoOut, summary="Obtener préstamo")
def get_prestamo(
    prestamo_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Obtiene un préstamo por ID. Cliente solo ve los suyos."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == prestamo_id).first()

    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")

    if current.rol == RolUsuario.CLIENTE and prestamo.cliente_id != current.id:
        raise HTTPException(status_code=403, detail="Acceso denegado")

    # Actualizar estados vencidos al consultar
    prestamo_service._verificar_estado_prestamo(db, prestamo)
    db.commit()

    return prestamo


@router.put("/{prestamo_id}", response_model=PrestamoOut, summary="Actualizar préstamo")
def update_prestamo(
    prestamo_id: int,
    data: PrestamoUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin actualiza estado u observaciones de un préstamo."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == prestamo_id).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(prestamo, field, value)

    db.commit()
    db.refresh(prestamo)
    return prestamo


@router.get("/{prestamo_id}/calcular-liquidacion", response_model=PrestamoLiquidacionCalculoResponse, summary="Calcular liquidación anticipada")
def calcular_liquidacion(
    prestamo_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Calcula el desglose exacto para liquidar el préstamo hoy (solo Admin)."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == prestamo_id).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")
    
    try:
        res = prestamo_service.calcular_liquidacion_prestamo(db, prestamo)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{prestamo_id}/liquidar", response_model=PagoOut, summary="Liquidar préstamo anticipadamente")
def liquidar_prestamo(
    prestamo_id: int,
    data: PrestamoLiquidarRequest,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Procesa la liquidación anticipada de un préstamo (solo Admin)."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == prestamo_id).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")

    try:
        pago = prestamo_service.liquidar_prestamo_anticipado(
            db=db,
            prestamo=prestamo,
            total_pagado=data.total_pagado,
            metodo_pago=data.metodo_pago,
            banco=data.banco,
            referencia=data.referencia,
            observaciones=data.observaciones,
            user=admin,
        )
        return pago
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
