"""
Configuración central de la aplicación usando Pydantic Settings.
Lee variables de entorno desde archivo .env automáticamente.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",   # Ignorar variables extra del .env (ej. POSTGRES_USER para Docker)
    )

    # App
    APP_NAME: str = "RangoTePresta"
    APP_ENV: str = "development"
    DEBUG: bool = True
    FRONTEND_URL: str = "http://localhost:5173"

    # Base de datos
    DATABASE_URL: str = "postgresql://prestamito_user:prestamito_pass@localhost:5432/prestamito_db"

    # JWT
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Admin seed
    ADMIN_EMAIL: str = "admin@rangotepresta.com"
    ADMIN_PASSWORD: str = "Admin123!"
    ADMIN_NOMBRE: str = "Super"
    ADMIN_APELLIDO: str = "Admin"

    # Moneda
    CURRENCY_SYMBOL: str = "C$"
    CURRENCY_CODE: str = "NIO"


@lru_cache()
def get_settings() -> Settings:
    """Retorna instancia cacheada de Settings."""
    return Settings()


settings = get_settings()
