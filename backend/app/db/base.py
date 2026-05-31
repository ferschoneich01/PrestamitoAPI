"""
Inicialización de SQLAlchemy: Base declarativa y metadata.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base para todos los modelos SQLAlchemy."""
    pass

# Nota: Los modelos no se importan aquí para evitar dependencias circulares.
# Alembic o los scripts de inicio deben importarlos explícitamente donde sea necesario.
