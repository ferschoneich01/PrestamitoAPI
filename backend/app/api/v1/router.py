"""
Router principal de la API v1.
Agrupa todos los sub-routers de endpoints.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import auth, clientes, cuotas, pagos, prestamos, reportes

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(clientes.router)
api_router.include_router(prestamos.router)
api_router.include_router(cuotas.router)
api_router.include_router(pagos.router)
api_router.include_router(reportes.router)
