"""
Endpoints de cuotas.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_active_user, require_admin
from app.models.cuota import Cuota
from app.models.prestamo import Prestamo
from app.models.usuario import RolUsuario, Usuario
from app.schemas.cuota import CuotaOut, CuotaUpdate

router = APIRouter(prefix="/cuotas", tags=["Cuotas"])


@router.get("/prestamo/{prestamo_id}", response_model=list[CuotaOut], summary="Cuotas de un préstamo")
def get_cuotas_prestamo(
    prestamo_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Lista todas las cuotas de un préstamo."""
    prestamo = db.query(Prestamo).filter(Prestamo.id == prestamo_id).first()
    if not prestamo:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")

    # Cliente solo ve sus cuotas
    if current.rol == RolUsuario.CLIENTE and prestamo.cliente_id != current.id:
        raise HTTPException(status_code=403, detail="Acceso denegado")

    return (
        db.query(Cuota)
        .filter(Cuota.prestamo_id == prestamo_id)
        .order_by(Cuota.numero_cuota)
        .all()
    )


@router.get("/{cuota_id}", response_model=CuotaOut, summary="Obtener cuota")
def get_cuota(
    cuota_id: int,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_active_user),
):
    """Obtiene una cuota por ID."""
    cuota = db.query(Cuota).filter(Cuota.id == cuota_id).first()
    if not cuota:
        raise HTTPException(status_code=404, detail="Cuota no encontrada")

    if current.rol == RolUsuario.CLIENTE and cuota.prestamo.cliente_id != current.id:
        raise HTTPException(status_code=403, detail="Acceso denegado")

    return cuota


@router.put("/{cuota_id}", response_model=CuotaOut, summary="Actualizar cuota")
def update_cuota(
    cuota_id: int,
    data: CuotaUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Admin actualiza el estado de una cuota manualmente."""
    cuota = db.query(Cuota).filter(Cuota.id == cuota_id).first()
    if not cuota:
        raise HTTPException(status_code=404, detail="Cuota no encontrada")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(cuota, field, value)

    db.commit()
    db.refresh(cuota)
    return cuota
