"""
Sesión de SQLAlchemy: engine y SessionLocal factory.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Crear engine de PostgreSQL
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,        # Detecta conexiones caídas
    pool_size=10,              # Conexiones en el pool
    max_overflow=20,           # Conexiones extra permitidas
    echo=settings.DEBUG,       # Log SQL en modo debug
)

# Factory de sesiones
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)
