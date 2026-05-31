"""
Script de inicialización de la base de datos.
Crea tablas y carga datos semilla (admin + datos de ejemplo).
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import engine
from app.models.usuario import Usuario, RolUsuario, EstadoUsuario
from app.models.prestamo import Prestamo, EstadoPrestamo, TipoInteres
from app.models.cuota import Cuota, EstadoCuota
from app.models.pago import Pago, MetodoPago


def init_db() -> None:
    """Crea todas las tablas si no existen."""
    Base.metadata.create_all(bind=engine)
    # Ejecutar migración simple para añadir la columna 'banco' y 'estado' a 'pagos' si ya existía la tabla
    with engine.connect() as conn:
        try:
            from sqlalchemy import text
            conn.execute(text("ALTER TABLE pagos ADD COLUMN IF NOT EXISTS banco VARCHAR(100)"))
            conn.execute(text("ALTER TABLE pagos ADD COLUMN IF NOT EXISTS estado VARCHAR(20) DEFAULT 'APROBADO'"))
            # Asegurar que los valores existentes sean en mayúscula 'APROBADO' para coincidir con el Enum
            conn.execute(text("UPDATE pagos SET estado = 'APROBADO' WHERE estado = 'aprobado'"))
            conn.execute(text("ALTER TABLE pagos ALTER COLUMN estado SET DEFAULT 'APROBADO'"))
            conn.commit()
        except Exception:
            pass

    # Migración para pagos parciales: añadir monto_pagado a cuotas y el valor 'parcial' al enum
    with engine.connect() as conn:
        try:
            from sqlalchemy import text
            # Añadir columna monto_pagado si no existe
            conn.execute(text("ALTER TABLE cuotas ADD COLUMN IF NOT EXISTS monto_pagado NUMERIC(12,2) NOT NULL DEFAULT 0"))
            # Añadir valor 'parcial' al enum de PostgreSQL (ignorar si ya existe)
            conn.execute(text("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'parcial' AND enumtypid = (SELECT oid FROM pg_type WHERE typname = 'estadocuota')) THEN ALTER TYPE estadocuota ADD VALUE 'parcial'; END IF; END $$;"))
            conn.commit()
        except Exception:
            pass


def seed_db(db: Session) -> None:
    """Carga datos iniciales de prueba si la BD está vacía."""

    # ── Admin por defecto ──────────────────────────────────
    if db.query(Usuario).filter(Usuario.rol == RolUsuario.ADMIN).first():
        return  # Ya fue seedeado

    admin = Usuario(
        nombres="Super",
        apellidos="Admin",
        cedula="000-000000-0000A",
        telefono="0000-0000",
        email="admin@rangotepresta.com",
        password_hash=hash_password("Admin123!"),
        rol=RolUsuario.ADMIN,
        estado=EstadoUsuario.ACTIVO,
        activo=True,
    )
    db.add(admin)
    db.flush()

    # ── Clientes de ejemplo ────────────────────────────────
    clientes_data = [
        {
            "nombres": "Carlos",
            "apellidos": "Martínez López",
            "cedula": "001-200385-0012K",
            "telefono": "8765-4321",
            "direccion": "Bo. San Judas, Managua",
            "email": "carlos.martinez@email.com",
            "password_hash": hash_password("Cliente123!"),
        },
        {
            "nombres": "María",
            "apellidos": "González Ruiz",
            "cedula": "001-150690-0045M",
            "telefono": "8123-4567",
            "direccion": "Barrio Los Robles, Managua",
            "email": "maria.gonzalez@email.com",
            "password_hash": hash_password("Cliente123!"),
        },
        {
            "nombres": "José",
            "apellidos": "Hernández Castro",
            "cedula": "001-090178-0089J",
            "telefono": "8987-6543",
            "direccion": "Reparto Schick, Managua",
            "email": "jose.hernandez@email.com",
            "password_hash": hash_password("Cliente123!"),
        },
    ]

    clientes = []
    for data in clientes_data:
        c = Usuario(
            rol=RolUsuario.CLIENTE,
            estado=EstadoUsuario.ACTIVO,
            activo=True,
            **data,
        )
        db.add(c)
        clientes.append(c)

    db.flush()

    # ── Préstamos de ejemplo ───────────────────────────────
    hoy = date.today()
    ahora = datetime.now(timezone.utc)

    def to_dt(d: date) -> datetime:
        """Convierte date a datetime con timezone UTC."""
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)

    prestamo1 = Prestamo(
        cliente_id=clientes[0].id,
        monto=Decimal("10000.00"),
        interes_porcentaje=Decimal("5.00"),
        interes_tipo=TipoInteres.MENSUAL,
        cantidad_cuotas=6,
        fecha_inicio=to_dt(hoy - timedelta(days=90)),
        estado=EstadoPrestamo.ACTIVO,
        observaciones="Préstamo para mejoras del hogar",
        creado_por_id=admin.id,
    )
    db.add(prestamo1)
    db.flush()

    # Calcular y persistir cuotas del prestamo1
    _generar_cuotas_seed(db, prestamo1, to_dt(hoy - timedelta(days=90)))

    prestamo2 = Prestamo(
        cliente_id=clientes[1].id,
        monto=Decimal("5000.00"),
        interes_porcentaje=Decimal("3.00"),
        interes_tipo=TipoInteres.MENSUAL,
        cantidad_cuotas=3,
        fecha_inicio=to_dt(hoy - timedelta(days=30)),
        estado=EstadoPrestamo.ACTIVO,
        observaciones="Préstamo personal",
        creado_por_id=admin.id,
    )
    db.add(prestamo2)
    db.flush()
    _generar_cuotas_seed(db, prestamo2, to_dt(hoy - timedelta(days=30)))

    prestamo3 = Prestamo(
        cliente_id=clientes[2].id,
        monto=Decimal("2000.00"),
        interes_porcentaje=Decimal("4.00"),
        interes_tipo=TipoInteres.MENSUAL,
        cantidad_cuotas=4,
        fecha_inicio=to_dt(hoy - timedelta(days=120)),
        estado=EstadoPrestamo.PAGADO,
        observaciones="Completamente pagado",
        creado_por_id=admin.id,
    )
    db.add(prestamo3)
    db.flush()
    _generar_cuotas_seed(db, prestamo3, to_dt(hoy - timedelta(days=120)), pagado=True)

    db.commit()


def _generar_cuotas_seed(
    db: Session,
    prestamo: "Prestamo",
    fecha_inicio: datetime,
    pagado: bool = False,
) -> None:
    """Helper para generar cuotas de ejemplo (fecha_inicio debe ser datetime con tzinfo)."""
    interes = prestamo.interes_porcentaje / Decimal("100")
    total = prestamo.monto * (1 + interes * prestamo.cantidad_cuotas)
    monto_cuota = round(total / prestamo.cantidad_cuotas, 2)

    # Actualizar totales en el préstamo
    prestamo.total_pagar = total
    prestamo.monto_cuota = monto_cuota
    prestamo.ganancia_esperada = total - prestamo.monto

    dias = 30 if prestamo.interes_tipo == TipoInteres.MENSUAL else 7

    ahora = datetime.now(timezone.utc)
    for i in range(1, prestamo.cantidad_cuotas + 1):
        fecha_venc = fecha_inicio + timedelta(days=dias * i)

        if pagado:
            estado_cuota = EstadoCuota.PAGADA
            fecha_pago = fecha_venc - timedelta(days=2)
        elif fecha_venc < ahora:
            # Alternar pagada/vencida para variedad en demo
            estado_cuota = EstadoCuota.PAGADA if i % 2 == 0 else EstadoCuota.VENCIDA
            fecha_pago = fecha_venc - timedelta(days=1) if estado_cuota == EstadoCuota.PAGADA else None
        else:
            estado_cuota = EstadoCuota.PENDIENTE
            fecha_pago = None

        cuota = Cuota(
            prestamo_id=prestamo.id,
            numero_cuota=i,
            fecha_vencimiento=fecha_venc,
            monto=monto_cuota,
            estado=estado_cuota,
            fecha_pago=fecha_pago,
        )
        db.add(cuota)
