-- =====================================================
-- RangoTePresta — Script SQL inicial
-- Extensiones y configuración inicial de PostgreSQL
-- =====================================================

-- Extensión para UUIDs (opcional, por si se necesita en el futuro)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Configurar timezone
SET timezone = 'America/Managua';

-- Las tablas son creadas automáticamente por SQLAlchemy al arrancar el backend.
-- Este script se ejecuta cuando el contenedor de PostgreSQL se inicializa por primera vez.

-- Índices adicionales de rendimiento (se agregan después de que SQLAlchemy crea las tablas)
-- Nota: SQLAlchemy crea los índices definidos en los modelos automáticamente.

SELECT 'RangoTePresta DB inicializada correctamente' AS mensaje;
