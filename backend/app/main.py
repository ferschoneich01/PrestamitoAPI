"""
Punto de entrada principal de la aplicación FastAPI.
Configura CORS, rate limiting, manejo de errores y monta el router.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.init_db import init_db, seed_db
from app.db.session import SessionLocal


# ─────────────────────────────────────────────
# Lifespan (startup / shutdown)
# ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa la BD y carga datos semilla al arrancar."""
    logger.info(f"🚀 Iniciando {settings.APP_NAME}...")
    init_db()
    db = SessionLocal()
    try:
        seed_db(db)
        logger.info("✅ Base de datos inicializada correctamente")
    except Exception as e:
        logger.error(f"❌ Error inicializando BD: {e}")
        db.rollback()
    finally:
        db.close()
    yield
    logger.info("👋 Apagando servidor...")


# ─────────────────────────────────────────────
# Rate Limiter
# ─────────────────────────────────────────────

limiter = Limiter(key_func=get_remote_address)


# ─────────────────────────────────────────────
# Aplicación FastAPI
# ─────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "API REST para la gestión de préstamos personales flexibles. "
        "Sistema fintech con roles Admin y Cliente, cuotas automáticas, "
        "reportería y exportación a Excel/PDF."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — permitir frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# Manejo global de errores
# ─────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Error no manejado: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Error interno del servidor"},
    )


# ─────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────

app.include_router(api_router)


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────

@app.get("/health", tags=["Sistema"], summary="Health check")
def health_check():
    """Verifica que la API esté activa."""
    return {"status": "ok", "app": settings.APP_NAME, "version": "1.0.0"}
