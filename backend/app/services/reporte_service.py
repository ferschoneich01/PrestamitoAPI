"""
Servicio de reportes: queries agregadas para métricas y exportación.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
import io

from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from app.models.cuota import Cuota, EstadoCuota
from app.models.pago import Pago
from app.models.prestamo import EstadoPrestamo, Prestamo
from app.models.usuario import RolUsuario, Usuario


# ─────────────────────────────────────────────
# Dashboard Admin
# ─────────────────────────────────────────────

def get_dashboard_stats(db: Session) -> dict:
    """Retorna todas las métricas para el dashboard de administración."""
    ahora = datetime.now(timezone.utc)

    # Total prestado (suma de montos de préstamos activos + pagados)
    total_prestado = db.query(
        func.coalesce(func.sum(Prestamo.monto), 0)
    ).filter(
        Prestamo.estado.in_([EstadoPrestamo.ACTIVO, EstadoPrestamo.PAGADO, EstadoPrestamo.ATRASADO])
    ).scalar() or Decimal("0")

    # Total recuperado (suma de pagos)
    total_recuperado = db.query(
        func.coalesce(func.sum(Pago.monto_pagado), 0)
    ).scalar() or Decimal("0")

    # Ganancias reales (pagos - capital devuelto)
    # Simplificado: total recuperado - capital de préstamos
    ganancias_esperadas = db.query(
        func.coalesce(func.sum(Prestamo.ganancia_esperada), 0)
    ).filter(
        Prestamo.estado.in_([EstadoPrestamo.PAGADO])
    ).scalar() or Decimal("0")

    # Clientes activos
    clientes_activos = db.query(func.count(Usuario.id)).filter(
        Usuario.rol == RolUsuario.CLIENTE,
        Usuario.activo == True,
    ).scalar() or 0

    # Clientes morosos (tienen préstamos ATRASADOS)
    clientes_morosos = db.query(func.count(func.distinct(Prestamo.cliente_id))).filter(
        Prestamo.estado == EstadoPrestamo.ATRASADO
    ).scalar() or 0

    # Préstamos activos
    prestamos_activos = db.query(func.count(Prestamo.id)).filter(
        Prestamo.estado == EstadoPrestamo.ACTIVO
    ).scalar() or 0

    # Préstamos atrasados
    prestamos_atrasados = db.query(func.count(Prestamo.id)).filter(
        Prestamo.estado == EstadoPrestamo.ATRASADO
    ).scalar() or 0

    # Cuotas vencidas
    cuotas_vencidas = db.query(func.count(Cuota.id)).filter(
        Cuota.estado == EstadoCuota.VENCIDA
    ).scalar() or 0

    # Próximos vencimientos (próximos 7 días)
    en_7_dias = ahora + timedelta(days=7)
    proximos_vencimientos = db.query(func.count(Cuota.id)).filter(
        Cuota.estado == EstadoCuota.PENDIENTE,
        Cuota.fecha_vencimiento <= en_7_dias,
        Cuota.fecha_vencimiento >= ahora,
    ).scalar() or 0

    # Pagos recientes (últimos 10)
    pagos_recientes = (
        db.query(Pago)
        .order_by(Pago.fecha_pago.desc())
        .limit(10)
        .all()
    )

    return {
        "total_prestado": float(total_prestado),
        "total_recuperado": float(total_recuperado),
        "ganancias_esperadas": float(ganancias_esperadas),
        "clientes_activos": clientes_activos,
        "clientes_morosos": clientes_morosos,
        "prestamos_activos": prestamos_activos,
        "prestamos_atrasados": prestamos_atrasados,
        "cuotas_vencidas": cuotas_vencidas,
        "proximos_vencimientos": proximos_vencimientos,
        "pagos_recientes": pagos_recientes,
    }


def get_ingresos_mensuales(db: Session, year: int) -> list[dict]:
    """Retorna ingresos mensuales del año especificado."""
    resultados = (
        db.query(
            extract("month", Pago.fecha_pago).label("mes"),
            func.sum(Pago.monto_pagado).label("total"),
        )
        .filter(extract("year", Pago.fecha_pago) == year)
        .group_by(extract("month", Pago.fecha_pago))
        .all()
    )

    meses_nombres = [
        "Ene", "Feb", "Mar", "Abr", "May", "Jun",
        "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
    ]

    # Crear array con los 12 meses (0 si sin datos)
    datos = {int(r.mes): float(r.total) for r in resultados}
    return [
        {"mes": meses_nombres[i], "total": datos.get(i + 1, 0.0)}
        for i in range(12)
    ]


def get_ganancias_por_rango(
    db: Session,
    fecha_inicio: datetime,
    fecha_fin: datetime,
) -> dict:
    """Calcula ganancias dentro de un rango de fechas."""
    total_cobrado = db.query(
        func.coalesce(func.sum(Pago.monto_pagado), 0)
    ).filter(
        Pago.fecha_pago >= fecha_inicio,
        Pago.fecha_pago <= fecha_fin,
    ).scalar() or Decimal("0")

    capital_prestado = db.query(
        func.coalesce(func.sum(Prestamo.monto), 0)
    ).filter(
        Prestamo.fecha_inicio >= fecha_inicio,
        Prestamo.fecha_inicio <= fecha_fin,
    ).scalar() or Decimal("0")

    return {
        "fecha_inicio": fecha_inicio.isoformat(),
        "fecha_fin": fecha_fin.isoformat(),
        "total_cobrado": float(total_cobrado),
        "capital_prestado": float(capital_prestado),
        "ganancia_neta": float(total_cobrado - capital_prestado),
    }


def get_clientes_morosos(db: Session) -> list[dict]:
    """Lista de clientes con préstamos atrasados y cuotas vencidas."""
    prestamos_atrasados = (
        db.query(Prestamo)
        .filter(Prestamo.estado == EstadoPrestamo.ATRASADO)
        .join(Usuario, Prestamo.cliente_id == Usuario.id)
        .all()
    )

    resultado = []
    for p in prestamos_atrasados:
        cuotas_vencidas = [
            c for c in p.cuotas if c.estado == EstadoCuota.VENCIDA
        ]
        monto_vencido = sum(c.monto for c in cuotas_vencidas)
        resultado.append({
            "prestamo_id": p.id,
            "cliente_id": p.cliente_id,
            "cliente_nombre": p.cliente.nombre_completo if p.cliente else "—",
            "cliente_telefono": p.cliente.telefono if p.cliente else "—",
            "monto_prestamo": float(p.monto),
            "cuotas_vencidas": len(cuotas_vencidas),
            "monto_vencido": float(monto_vencido),
        })

    return resultado


# ─────────────────────────────────────────────
# Exportación Excel
# ─────────────────────────────────────────────

def exportar_pagos_excel(db: Session) -> bytes:
    """Genera un archivo Excel con todos los pagos."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Historial de Pagos"

    # Encabezados
    headers = [
        "ID", "Préstamo ID", "Cliente", "Monto Pagado (C$)",
        "Fecha Pago", "Método", "Referencia", "Observaciones",
    ]
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    # Datos
    pagos = db.query(Pago).join(Prestamo).join(
        Usuario, Prestamo.cliente_id == Usuario.id
    ).order_by(Pago.fecha_pago.desc()).all()

    for row, pago in enumerate(pagos, 2):
        cliente_nombre = "—"
        if pago.prestamo and pago.prestamo.cliente:
            cliente_nombre = pago.prestamo.cliente.nombre_completo

        ws.append([
            pago.id,
            pago.prestamo_id,
            cliente_nombre,
            float(pago.monto_pagado),
            pago.fecha_pago.strftime("%Y-%m-%d %H:%M") if pago.fecha_pago else "—",
            pago.metodo_pago.value if pago.metodo_pago else "—",
            pago.referencia or "—",
            pago.observaciones or "—",
        ])

    # Ajustar ancho de columnas
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max(12, max_len + 2)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.read()


def exportar_morosos_excel(db: Session) -> bytes:
    """Genera Excel con lista de clientes morosos."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    morosos = get_clientes_morosos(db)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Clientes Morosos"

    headers = [
        "Préstamo ID", "Cliente", "Teléfono",
        "Monto Préstamo (C$)", "Cuotas Vencidas", "Monto Vencido (C$)",
    ]
    header_fill = PatternFill(start_color="C0392B", end_color="C0392B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row, m in enumerate(morosos, 2):
        ws.append([
            m["prestamo_id"],
            m["cliente_nombre"],
            m["cliente_telefono"],
            m["monto_prestamo"],
            m["cuotas_vencidas"],
            m["monto_vencido"],
        ])

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max(12, max_len + 2)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.read()


# ─────────────────────────────────────────────
# Exportación PDF
# ─────────────────────────────────────────────

def exportar_morosos_pdf(db: Session) -> bytes:
    """Genera PDF con lista de clientes morosos."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    morosos = get_clientes_morosos(db)
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    styles = getSampleStyleSheet()
    elements = []

    # Título
    elements.append(Paragraph("RangoTePresta — Clientes Morosos", styles["Title"]))
    elements.append(Spacer(1, 0.2 * inch))

    # Tabla
    data = [["Préstamo ID", "Cliente", "Teléfono", "Monto (C$)", "Cuotas Vencidas", "Vencido (C$)"]]
    for m in morosos:
        data.append([
            str(m["prestamo_id"]),
            m["cliente_nombre"],
            m["cliente_telefono"],
            f"C$ {m['monto_prestamo']:,.2f}",
            str(m["cuotas_vencidas"]),
            f"C$ {m['monto_vencido']:,.2f}",
        ])

    table = Table(data, colWidths=[1 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C0392B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FDEDEC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
    ]))
    elements.append(table)

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()
