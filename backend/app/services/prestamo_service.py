"""
Servicio de préstamos: lógica de negocio central.
- Cálculo de totales, cuotas, intereses
- Generación automática de cuotas al crear préstamo
- Actualización de estados según pagos
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy.orm import Session

from app.models.cuota import Cuota, EstadoCuota
from app.models.pago import Pago, EstadoPago
from app.models.prestamo import EstadoPrestamo, Prestamo, TipoInteres
from app.models.usuario import Usuario
from app.schemas.prestamo import PrestamoCalculoResponse, PrestamoCreate
from app.schemas.cuota import CuotaDesglose


# ─────────────────────────────────────────────
# Cálculos financieros
# ─────────────────────────────────────────────


def calcular_desglose_cuota(cuota: Cuota, prestamo: Prestamo) -> CuotaDesglose:
    """
    Calcula el desglose de capital, interés, pagado y pendiente de una cuota.
    """
    capital_por_cuota = (prestamo.monto / Decimal(prestamo.cantidad_cuotas)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    # La última cuota absorbe residuo
    if cuota.numero_cuota == prestamo.cantidad_cuotas:
        capital = prestamo.monto - (capital_por_cuota * (prestamo.cantidad_cuotas - 1))
    else:
        capital = capital_por_cuota

    interes = (cuota.monto - capital).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    monto_pagado = Decimal(cuota.monto_pagado or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    pendiente = (cuota.monto - monto_pagado).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return CuotaDesglose(
        cuota_id=cuota.id,
        numero_cuota=cuota.numero_cuota,
        monto_total=cuota.monto,
        capital=capital,
        interes=interes,
        monto_pagado=monto_pagado,
        pendiente=pendiente,
        estado=cuota.estado,
    )

def calcular_prestamo(
    monto: Decimal,
    interes_porcentaje: Decimal,
    interes_tipo: TipoInteres,
    cantidad_cuotas: int,
) -> PrestamoCalculoResponse:
    """
    Calcula totales del préstamo usando interés simple.
    
    Fórmula:
        total = monto + (monto * tasa * cuotas)
        cuota = total / cantidad_cuotas
    """
    tasa = interes_porcentaje / Decimal("100")
    ganancia = (monto * tasa * cantidad_cuotas).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    total = monto + ganancia
    monto_cuota = (total / cantidad_cuotas).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    # Ajustar última cuota por redondeo
    diferencia = total - (monto_cuota * cantidad_cuotas)
    if diferencia != 0:
        total = monto_cuota * cantidad_cuotas  # usar el total redondeado

    dias = 30 if interes_tipo == TipoInteres.MENSUAL else 7

    return PrestamoCalculoResponse(
        total_pagar=total,
        ganancia_esperada=ganancia,
        monto_cuota=monto_cuota,
        dias_por_cuota=dias,
    )


# ─────────────────────────────────────────────
# Creación de préstamo con cuotas
# ─────────────────────────────────────────────

def crear_prestamo(
    db: Session,
    data: PrestamoCreate,
    admin: Usuario,
) -> Prestamo:
    """
    Crea un préstamo y genera automáticamente todas sus cuotas.
    """
    calculo = calcular_prestamo(
        monto=data.monto,
        interes_porcentaje=data.interes_porcentaje,
        interes_tipo=data.interes_tipo,
        cantidad_cuotas=data.cantidad_cuotas,
    )

    dias = calculo.dias_por_cuota
    fecha_fin = data.fecha_inicio + timedelta(days=dias * data.cantidad_cuotas)

    prestamo = Prestamo(
        cliente_id=data.cliente_id,
        creado_por_id=admin.id,
        monto=data.monto,
        interes_porcentaje=data.interes_porcentaje,
        interes_tipo=data.interes_tipo,
        total_pagar=calculo.total_pagar,
        ganancia_esperada=calculo.ganancia_esperada,
        cantidad_cuotas=data.cantidad_cuotas,
        monto_cuota=calculo.monto_cuota,
        fecha_inicio=data.fecha_inicio,
        fecha_fin=fecha_fin,
        estado=EstadoPrestamo.ACTIVO,
        observaciones=data.observaciones,
    )
    db.add(prestamo)
    db.flush()  # Obtener ID del préstamo

    # Generar cuotas
    for i in range(1, data.cantidad_cuotas + 1):
        fecha_venc = data.fecha_inicio + timedelta(days=dias * i)
        cuota_monto = calculo.monto_cuota

        # La última cuota absorbe el centavo de diferencia si existe
        if i == data.cantidad_cuotas:
            total_previas = calculo.monto_cuota * (data.cantidad_cuotas - 1)
            cuota_monto = calculo.total_pagar - total_previas

        cuota = Cuota(
            prestamo_id=prestamo.id,
            numero_cuota=i,
            fecha_vencimiento=fecha_venc,
            monto=cuota_monto,
            estado=EstadoCuota.PENDIENTE,
        )
        db.add(cuota)

    db.commit()
    db.refresh(prestamo)
    return prestamo


# ─────────────────────────────────────────────
# Registro de pago y actualización de estados
# ─────────────────────────────────────────────

def registrar_pago(
    db: Session,
    prestamo: Prestamo,
    cuota_id: Optional[int],
    monto_pagado: Decimal,
    fecha_pago: datetime,
    metodo_pago: str,
    referencia: Optional[str],
    observaciones: Optional[str],
    user: Usuario,
    banco: Optional[str] = None,
    estado: EstadoPago = EstadoPago.APROBADO,
) -> Pago:
    """
    Registra un pago y actualiza el estado de la cuota y el préstamo (si está aprobado).
    """
    # Si se especificó cuota y está aprobado, actualizar su saldo
    cuota: Optional[Cuota] = None
    if cuota_id and estado == EstadoPago.APROBADO:
        cuota = db.query(Cuota).filter(
            Cuota.id == cuota_id,
            Cuota.prestamo_id == prestamo.id,
        ).first()
        if cuota and cuota.estado != EstadoCuota.PAGADA:
            # Acumular el monto pagado en la cuota
            monto_pagado_actual = Decimal(cuota.monto_pagado or 0)
            monto_nuevo_abono = Decimal(monto_pagado)
            nuevo_total = (monto_pagado_actual + monto_nuevo_abono).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            cuota.monto_pagado = nuevo_total

            monto_cuota = Decimal(cuota.monto)
            if nuevo_total >= monto_cuota:
                # La cuota queda completamente pagada
                cuota.estado = EstadoCuota.PAGADA
                cuota.fecha_pago = fecha_pago
            else:
                # Pago parcial: cuota no está completamente pagada
                cuota.estado = EstadoCuota.parcial

    # Crear registro de pago
    pago = Pago(
        prestamo_id=prestamo.id,
        cuota_id=cuota_id,
        registrado_por_id=user.id,
        monto_pagado=monto_pagado,
        fecha_pago=fecha_pago,
        metodo_pago=metodo_pago,
        estado=estado,
        referencia=referencia,
        banco=banco,
        observaciones=observaciones,
    )
    db.add(pago)
    db.flush()

    # Verificar si todas las cuotas están pagadas → marcar préstamo como PAGADO (si está aprobado)
    if estado == EstadoPago.APROBADO:
        _verificar_estado_prestamo(db, prestamo)
 
    db.commit()
    db.refresh(pago)
    return pago


def procesar_aprobacion_pago(
    db: Session,
    pago: Pago,
    aprobar: bool,
) -> Pago:
    """
    Aprueba o rechaza un pago reportado por un cliente.
    Si se aprueba:
    - Cambia estado a APROBADO.
    - Si tiene cuota_id, marca la cuota como PAGADA y guarda fecha_pago.
    - Recalcula/verifica el estado del préstamo.
    Si se rechaza:
    - Cambia estado a RECHAZADO.
    """
    if pago.estado != EstadoPago.PENDIENTE:
        raise ValueError("El pago ya ha sido procesado")

    if aprobar:
        pago.estado = EstadoPago.APROBADO
        if pago.cuota_id:
            cuota = db.query(Cuota).filter(Cuota.id == pago.cuota_id).first()
            if cuota and cuota.estado != EstadoCuota.PAGADA:
                # Acumular el monto pagado en la cuota
                monto_pagado_actual = Decimal(cuota.monto_pagado or 0)
                monto_nuevo_abono = Decimal(pago.monto_pagado)
                nuevo_total = (monto_pagado_actual + monto_nuevo_abono).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                cuota.monto_pagado = nuevo_total

                monto_cuota = Decimal(cuota.monto)
                if nuevo_total >= monto_cuota:
                    # La cuota queda completamente pagada
                    cuota.estado = EstadoCuota.PAGADA
                    cuota.fecha_pago = pago.fecha_pago
                else:
                    # Pago parcial: cuota no está completamente pagada
                    cuota.estado = EstadoCuota.parcial

        # Verificar estado del préstamo
        _verificar_estado_prestamo(db, pago.prestamo)
    else:
        pago.estado = EstadoPago.RECHAZADO

    db.commit()
    db.refresh(pago)
    return pago


def _verificar_estado_prestamo(db: Session, prestamo: Prestamo) -> None:
    """
    Actualiza el estado del préstamo según el estado de sus cuotas.
    - Si todas pagadas → PAGADO
    - Si alguna vencida → ATRASADO
    - Si no hay vencidas y no están todas pagadas → ACTIVO
    """
    ahora = datetime.now(timezone.utc)
    cuotas = db.query(Cuota).filter(Cuota.prestamo_id == prestamo.id).all()

    if not cuotas:
        return

    # Marcar cuotas vencidas automáticamente
    for c in cuotas:
        if c.estado == EstadoCuota.PENDIENTE:
            fecha_venc = c.fecha_vencimiento
            if fecha_venc.tzinfo is None:
                fecha_venc = fecha_venc.replace(tzinfo=timezone.utc)
            if fecha_venc < ahora:
                c.estado = EstadoCuota.VENCIDA

    # Evaluar estado del préstamo
    todas_pagadas = all(c.estado == EstadoCuota.PAGADA for c in cuotas)
    alguna_vencida = any(c.estado == EstadoCuota.VENCIDA for c in cuotas)

    if todas_pagadas:
        prestamo.estado = EstadoPrestamo.PAGADO
    elif alguna_vencida:
        prestamo.estado = EstadoPrestamo.ATRASADO
    else:
        # PARCIAL o PENDIENTE sin vencidas → préstamo ACTIVO
        prestamo.estado = EstadoPrestamo.ACTIVO


def actualizar_estados_vencidos(db: Session) -> int:
    """
    Tarea periódica: marca como VENCIDAS las cuotas que superaron su fecha.
    Retorna la cantidad de cuotas actualizadas.
    """
    ahora = datetime.now(timezone.utc)
    cuotas_vencidas = (
        db.query(Cuota)
        .filter(
            Cuota.estado == EstadoCuota.PENDIENTE,
            Cuota.fecha_vencimiento < ahora,
        )
        .all()
    )

    for cuota in cuotas_vencidas:
        cuota.estado = EstadoCuota.VENCIDA
        # Marcar préstamo como atrasado
        if cuota.prestamo and cuota.prestamo.estado == EstadoPrestamo.ACTIVO:
            cuota.prestamo.estado = EstadoPrestamo.ATRASADO
 
    db.commit()
    return len(cuotas_vencidas)


def calcular_liquidacion_prestamo(
    db: Session,
    prestamo: Prestamo,
    fecha_corte: Optional[datetime] = None,
) -> dict:
    """
    Calcula los montos exactos para la liquidación anticipada del préstamo a una fecha de corte dada.
    """
    if not fecha_corte:
        fecha_corte = datetime.now(timezone.utc)
    else:
        if fecha_corte.tzinfo is None:
            fecha_corte = fecha_corte.replace(tzinfo=timezone.utc)

    # 1. Obtener todas las cuotas ordenadas
    cuotas = sorted(prestamo.cuotas, key=lambda c: c.numero_cuota)
    
    # 2. Filtrar cuotas impagas
    cuotas_impagas = [c for c in cuotas if c.estado in (EstadoCuota.PENDIENTE, EstadoCuota.VENCIDA)]
    
    if not cuotas_impagas:
        return {
            "prestamo_id": prestamo.id,
            "capital_pendiente": Decimal("0.00"),
            "interes_acumulado": Decimal("0.00"),
            "interes_condonado": Decimal("0.00"),
            "total_a_liquidar": Decimal("0.00"),
            "cuota_actual_numero": 0,
            "dias_transcurridos": 0,
            "dias_totales_periodo": 0,
        }

    # 3. La cuota actual en curso es la primera impaga
    cuota_actual = cuotas_impagas[0]
    
    # Determinar el inicio del periodo para la cuota actual
    if cuota_actual.numero_cuota == 1:
        inicio_periodo = prestamo.fecha_inicio
    else:
        inicio_periodo = cuotas[cuota_actual.numero_cuota - 2].fecha_vencimiento

    if inicio_periodo.tzinfo is None:
        inicio_periodo = inicio_periodo.replace(tzinfo=timezone.utc)
        
    fecha_vencimiento_actual = cuota_actual.fecha_vencimiento
    if fecha_vencimiento_actual.tzinfo is None:
        fecha_vencimiento_actual = fecha_vencimiento_actual.replace(tzinfo=timezone.utc)

    # Calcular días totales del periodo y transcurridos
    dias_totales = (fecha_vencimiento_actual - inicio_periodo).days
    if dias_totales <= 0:
        dias_totales = 30  # fallback de seguridad

    dias_transcurridos = (fecha_corte - inicio_periodo).days
    if dias_transcurridos < 0:
        dias_transcurridos = 0
    elif dias_transcurridos > dias_totales:
        dias_transcurridos = dias_totales

    # 4. Calcular el capital e interés pendiente por cuota
    capital_pendiente = Decimal("0.00")
    interes_acumulado = Decimal("0.00")
    interes_condonado = Decimal("0.00")

    # Capital principal total
    capital_por_cuota_prev = (prestamo.monto / Decimal(prestamo.cantidad_cuotas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    for c in cuotas_impagas:
        # Calcular capital de esta cuota
        if c.numero_cuota == prestamo.cantidad_cuotas:
            # La última cuota absorbe el residuo del capital
            c_capital = prestamo.monto - (capital_por_cuota_prev * (prestamo.cantidad_cuotas - 1))
        else:
            c_capital = capital_por_cuota_prev

        # El interés de esta cuota
        c_interes = c.monto - c_capital

        # Agregar capital a capital_pendiente
        capital_pendiente += c_capital

        # Lógica de interés
        if c.id == cuota_actual.id:
            # Cuota actual en curso: se cobra interés proporcional al tiempo transcurrido
            c_interes_acumulado = (c_interes * Decimal(dias_transcurridos) / Decimal(dias_totales)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            c_interes_condonado = c_interes - c_interes_acumulado
            
            interes_acumulado += c_interes_acumulado
            interes_condonado += c_interes_condonado
        else:
            # Cuotas futuras: 100% del interés se condona
            interes_condonado += c_interes

    total_a_liquidar = capital_pendiente + interes_acumulado

    return {
        "prestamo_id": prestamo.id,
        "capital_pendiente": capital_pendiente,
        "interes_acumulado": interes_acumulado,
        "interes_condonado": interes_condonado,
        "total_a_liquidar": total_a_liquidar,
        "cuota_actual_numero": cuota_actual.numero_cuota,
        "dias_transcurridos": dias_transcurridos,
        "dias_totales_periodo": dias_totales,
    }


def liquidar_prestamo_anticipado(
    db: Session,
    prestamo: Prestamo,
    total_pagado: Decimal,
    metodo_pago: str,
    banco: Optional[str],
    referencia: Optional[str],
    observaciones: Optional[str],
    user: Usuario,
) -> Pago:
    """
    Liquida anticipadamente un préstamo, condonando intereses futuros y registrando el pago total.
    """
    # 1. Calcular liquidación exacta a fecha de corte de hoy
    liq = calcular_liquidacion_prestamo(db, prestamo)
    
    if liq["total_a_liquidar"] <= 0:
        raise ValueError("El préstamo ya está completamente pagado")

    # 2. Obtener cuotas ordenadas e impagas
    cuotas = sorted(prestamo.cuotas, key=lambda c: c.numero_cuota)
    cuotas_impagas = [c for c in cuotas if c.estado in (EstadoCuota.PENDIENTE, EstadoCuota.VENCIDA)]
    cuota_actual = cuotas_impagas[0]

    # 3. Ajustar cuotas impagas en la BD
    capital_por_cuota_prev = (prestamo.monto / Decimal(prestamo.cantidad_cuotas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    
    fecha_hoy = datetime.now(timezone.utc)

    for c in cuotas_impagas:
        # Calcular capital de esta cuota
        if c.numero_cuota == prestamo.cantidad_cuotas:
            c_capital = prestamo.monto - (capital_por_cuota_prev * (prestamo.cantidad_cuotas - 1))
        else:
            c_capital = capital_por_cuota_prev

        if c.id == cuota_actual.id:
            # Cuota en curso: capital + interés acumulado
            # Calcular proporcionalidad
            if cuota_actual.numero_cuota == 1:
                inicio_periodo = prestamo.fecha_inicio
            else:
                inicio_periodo = cuotas[cuota_actual.numero_cuota - 2].fecha_vencimiento
            
            dias_totales = (cuota_actual.fecha_vencimiento - inicio_periodo).days
            if dias_totales <= 0:
                dias_totales = 30
            dias_transcurridos = (fecha_hoy - inicio_periodo.replace(tzinfo=timezone.utc)).days
            if dias_transcurridos < 0:
                dias_transcurridos = 0
            elif dias_transcurridos > dias_totales:
                dias_transcurridos = dias_totales

            c_interes = c.monto - c_capital
            c_interes_acumulado = (c_interes * Decimal(dias_transcurridos) / Decimal(dias_totales)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            
            c.monto = c_capital + c_interes_acumulado
        else:
            # Cuotas futuras: Solo capital (sin intereses)
            c.monto = c_capital

        c.estado = EstadoCuota.PAGADA
        c.fecha_pago = fecha_hoy

    # 4. Registrar el Pago global en la BD
    # Asociamos el pago global a la cuota en curso
    pago = Pago(
        prestamo_id=prestamo.id,
        cuota_id=cuota_actual.id,
        registrado_por_id=user.id,
        monto_pagado=total_pagado,
        fecha_pago=fecha_hoy,
        metodo_pago=metodo_pago,
        estado=EstadoPago.APROBADO,
        referencia=referencia,
        banco=banco,
        observaciones=observaciones or "Liquidación anticipada del préstamo con condonación de intereses futuros",
    )
    db.add(pago)
    db.flush()

    # 5. Ajustar totales del Préstamo
    db.refresh(prestamo) # Recargar para que los montos modificados en las cuotas se sincronicen
    
    total_pagado_anterior = sum(p.monto_pagado for p in prestamo.pagos if p.estado == EstadoPago.APROBADO)
    
    prestamo.total_pagar = total_pagado_anterior
    prestamo.ganancia_esperada = total_pagado_anterior - prestamo.monto
    prestamo.estado = EstadoPrestamo.PAGADO

    db.commit()
    db.refresh(pago)
    db.refresh(prestamo)
    return pago
