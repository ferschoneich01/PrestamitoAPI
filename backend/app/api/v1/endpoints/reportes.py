"""
Endpoints de reportes y exportación.
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import io

from app.core.dependencies import get_db, require_admin
from app.models.usuario import Usuario
from app.services import reporte_service

router = APIRouter(prefix="/reportes", tags=["Reportes"])


@router.get("/dashboard", summary="Estadísticas del dashboard")
def get_dashboard(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Retorna todas las métricas para el dashboard administrativo."""
    stats = reporte_service.get_dashboard_stats(db)
    # Convertir pagos a dict simple para serialización
    stats["pagos_recientes"] = [
        {
            "id": p.id,
            "prestamo_id": p.prestamo_id,
            "monto_pagado": float(p.monto_pagado),
            "fecha_pago": p.fecha_pago.isoformat() if p.fecha_pago else None,
            "metodo_pago": p.metodo_pago.value if p.metodo_pago else None,
        }
        for p in stats["pagos_recientes"]
    ]
    return stats


@router.get("/ingresos-mensuales", summary="Ingresos por mes")
def get_ingresos_mensuales(
    year: int = Query(default=datetime.now().year, ge=2020, le=2099),
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Retorna ingresos agrupados por mes para el año indicado."""
    return reporte_service.get_ingresos_mensuales(db, year)


@router.get("/ganancias", summary="Ganancias por rango de fechas")
def get_ganancias(
    fecha_inicio: datetime = Query(...),
    fecha_fin: datetime = Query(...),
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Calcula ganancias en un rango de fechas."""
    return reporte_service.get_ganancias_por_rango(db, fecha_inicio, fecha_fin)


@router.get("/morosos", summary="Clientes morosos")
def get_morosos(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Lista clientes con préstamos atrasados y cuotas vencidas."""
    return reporte_service.get_clientes_morosos(db)


# ─────────────────────────────────────────────
# Exportaciones
# ─────────────────────────────────────────────

@router.get("/exportar/pagos/excel", summary="Exportar pagos a Excel")
def exportar_pagos_excel(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Descarga un archivo Excel con el historial de pagos."""
    data = reporte_service.exportar_pagos_excel(db)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=pagos_rangotepresta.xlsx"},
    )


@router.get("/exportar/morosos/excel", summary="Exportar morosos a Excel")
def exportar_morosos_excel(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Descarga un Excel con la lista de clientes morosos."""
    data = reporte_service.exportar_morosos_excel(db)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=morosos_rangotepresta.xlsx"},
    )


@router.get("/exportar/morosos/pdf", summary="Exportar morosos a PDF")
def exportar_morosos_pdf(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(require_admin),
):
    """Descarga un PDF con la lista de clientes morosos."""
    data = reporte_service.exportar_morosos_pdf(db)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=morosos_rangotepresta.pdf"},
    )
