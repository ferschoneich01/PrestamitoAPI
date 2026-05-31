"""
Endpoints de pagos.
"""
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_admin, get_current_active_user
from app.models.cuota import Cuota
from app.models.pago import Pago, EstadoPago
from app.models.prestamo import Prestamo
from app.models.usuario import RolUsuario, Usuario
from app.schemas.cuota import CuotaDesglose
from app.schemas.pago import PagoCreate, PagoOut, PagoPaginated
from app.services import prestamo_service

router = APIRouter(prefix="/pagos", tags=["Pagos"])


@router.get("/cuota/{cuota_id}/desglose", response_model=CuotaDesglose, summary="Desglose financiero de una cuota")
def get_desglose_cuota(
    cuota_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Retorna el desglose de capital, interés, monto pagado y pendiente de una cuota."""
    cuota = db.query(Cuota).filter(Cuota.id == cuota_id).first()
    if not cuota:
        raise HTTPException(status_code=404, detail="Cuota no encontrada")

    prestamo = cuota.prestamo
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo de la cuota no encontrado")

    # Validar acceso: cliente solo puede ver sus propias cuotas
    if current.rol == RolUsuario.CLIENTE and prestamo.cliente_id != current.id:
        raise HTTPException(status_code=403, detail="Acceso denegado")

    return prestamo_service.calcular_desglose_cuota(cuota, prestamo)




@router.post("", response_model=PagoOut, status_code=201, summary="Registrar pago")
def create_pago(
    data: PagoCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin registra un pago y actualiza el estado de la cuota y préstamo."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == data.prestamo_id).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")

    pago = prestamo_service.registrar_pago(
        db=db,
        prestamo=prestamo,
        cuota_id=data.cuota_id,
        monto_pagado=data.monto_pagado,
        fecha_pago=data.fecha_pago,
        metodo_pago=data.metodo_pago,
        referencia=data.referencia,
        banco=data.banco,
        observaciones=data.observaciones,
        user=admin,
    )
    return pago


@router.post("/reportar", response_model=PagoOut, status_code=201, summary="Cliente reporta un pago")
def reportar_pago_cliente(
    data: PagoCreate,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """El cliente reporta su propio pago por depósito o transferencia."""
    # Verificar que el préstamo pertenece al cliente
    prestamo = db.query(Prestamo).filter(
        Prestamo.id == data.prestamo_id,
        Prestamo.cliente_id == current.id
    ).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado o no pertenece al cliente")

    pago = prestamo_service.registrar_pago(
        db=db,
        prestamo=prestamo,
        cuota_id=data.cuota_id,
        monto_pagado=data.monto_pagado,
        fecha_pago=data.fecha_pago,
        metodo_pago=data.metodo_pago,
        referencia=data.referencia,
        banco=data.banco,
        observaciones=data.observaciones,
        user=current,
        estado=EstadoPago.PENDIENTE,
    )
    return pago


@router.get("", response_model=PagoPaginated, summary="Listar pagos")
def list_pagos(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    prestamo_id: Optional[int] = None,
    estado: Optional[EstadoPago] = None,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Lista pagos con filtros. Cliente solo ve los de sus préstamos."""
    query = db.query(Pago)

    if current.rol == RolUsuario.CLIENTE:
        # Solo pagos de préstamos del cliente
        query = query.join(Prestamo).filter(Prestamo.cliente_id == current.id)
    elif prestamo_id:
        query = query.filter(Pago.prestamo_id == prestamo_id)

    if estado:
        query = query.filter(Pago.estado == estado)

    total = query.count()
    pages = math.ceil(total / per_page) if total > 0 else 1
    items = query.order_by(Pago.fecha_pago.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return PagoPaginated(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.get("/{pago_id}", response_model=PagoOut, summary="Obtener pago")
def get_pago(
    pago_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Obtiene un pago por ID."""
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    if current.rol == RolUsuario.CLIENTE:
        if not pago.prestamo or pago.prestamo.cliente_id != current.id:
            raise HTTPException(status_code=403, detail="Acceso denegado")

    return pago


@router.post("/{pago_id}/aprobar", response_model=PagoOut, summary="Aprobar un pago pendiente")
def aprobar_pago(
    pago_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin aprueba un pago reportado por un cliente."""
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    try:
        pago = prestamo_service.procesar_aprobacion_pago(db, pago, aprobar=True)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return pago


@router.post("/{pago_id}/rechazar", response_model=PagoOut, summary="Rechazar un pago pendiente")
def rechazar_pago(
    pago_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin rechaza un pago reportado por un cliente."""
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    try:
        pago = prestamo_service.procesar_aprobacion_pago(db, pago, aprobar=False)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return pago
