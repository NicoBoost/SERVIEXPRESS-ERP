from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.utils import timezone

from apps.billing.models import Boleta
from apps.bookings.models import Reserva
from apps.inventory.models import MovimientoInventario, Repuesto
from apps.purchasing.models import OrdenCompra, RecepcionMercaderia
from apps.workorders.models import OrdenServicio


def _period(queryset, field, desde, hasta):
    if desde:
        inicio = timezone.make_aware(datetime.combine(desde, time.min))
        queryset = queryset.filter(**{f"{field}__gte": inicio})
    if hasta:
        fin_exclusivo = timezone.make_aware(
            datetime.combine(hasta + timedelta(days=1), time.min)
        )
        queryset = queryset.filter(**{f"{field}__lt": fin_exclusivo})
    return queryset


def construir_reporte(*, usuario, filtros):
    tipo = filtros["tipo"]
    if tipo == "boletas":
        if not usuario.has_perm("inventory.view_financial_reports"):
            raise PermissionDenied
    elif not usuario.has_perm("inventory.view_operational_reports"):
        raise PermissionDenied

    desde, hasta = filtros.get("desde"), filtros.get("hasta")
    estado = filtros.get("estado")
    columnas = []
    filas = []
    total = None
    nota = ""

    if tipo == "ordenes":
        registros = _period(
            OrdenServicio.objects.select_related("cliente", "vehiculo", "mecanico"),
            "fecha_apertura",
            desde,
            hasta,
        )
        if estado:
            registros = registros.filter(estado=estado)
        if filtros.get("mecanico"):
            registros = registros.filter(mecanico=filtros["mecanico"])
        columnas = ("Número", "Fecha", "Cliente", "Vehículo", "Mecánico", "Estado", "Total calculado")
        filas = [
            (
                row.numero,
                timezone.localtime(row.fecha_apertura).strftime("%d-%m-%Y"),
                str(row.cliente),
                row.vehiculo.patente,
                str(row.mecanico or "Sin asignar"),
                row.get_estado_display(),
                row.total,
            )
            for row in registros.order_by("-fecha_apertura")
        ]
        total = sum((row[-1] for row in filas), Decimal("0.00"))
    elif tipo == "reservas":
        registros = _period(
            Reserva.objects.select_related("cliente", "vehiculo", "mecanico"),
            "inicio",
            desde,
            hasta,
        )
        if estado:
            registros = registros.filter(estado=estado)
        if filtros.get("mecanico"):
            registros = registros.filter(mecanico=filtros["mecanico"])
        columnas = ("Fecha", "Cliente", "Vehículo", "Mecánico", "Estado")
        filas = [
            (
                timezone.localtime(row.inicio).strftime("%d-%m-%Y %H:%M"),
                str(row.cliente),
                row.vehiculo.patente,
                str(row.mecanico or "Sin asignar"),
                row.get_estado_display(),
            )
            for row in registros.order_by("-inicio")
        ]
    elif tipo == "compras":
        registros = _period(
            OrdenCompra.objects.select_related("proveedor"), "emitida_en", desde, hasta
        )
        if estado:
            registros = registros.filter(estado=estado)
        if filtros.get("proveedor"):
            registros = registros.filter(proveedor_id=filtros["proveedor"].pk)
        columnas = ("Orden", "Fecha", "Proveedor", "Estado", "Total solicitado")
        filas = [
            (
                row.numero,
                timezone.localtime(row.emitida_en).strftime("%d-%m-%Y"),
                row.proveedor.razon_social,
                row.get_estado_display(),
                row.total,
            )
            for row in registros.order_by("-emitida_en")
        ]
        total = sum((row[-1] for row in filas), Decimal("0.00"))
    elif tipo == "recepciones":
        registros = _period(
            RecepcionMercaderia.objects.select_related(
                "orden_compra__proveedor", "recibida_por"
            ),
            "recibida_en",
            desde,
            hasta,
        )
        columnas = ("Documento", "Orden", "Proveedor", "Fecha", "Registrada por", "Líneas")
        filas = [
            (
                row.numero_documento,
                row.orden_compra.numero,
                row.orden_compra.proveedor.razon_social,
                timezone.localtime(row.recibida_en).strftime("%d-%m-%Y"),
                row.recibida_por.get_username(),
                row.detalles.count(),
            )
            for row in registros.order_by("-recibida_en")
        ]
    elif tipo == "movimientos":
        registros = _period(
            MovimientoInventario.objects.select_related(
                "repuesto", "registrado_por_usuario"
            ),
            "creado_en",
            desde,
            hasta,
        )
        columnas = ("Fecha", "SKU", "Repuesto", "Tipo", "Cambio", "Referencia", "Usuario")
        filas = [
            (
                timezone.localtime(row.creado_en).strftime("%d-%m-%Y %H:%M"),
                row.repuesto.sku,
                row.repuesto.nombre,
                row.get_tipo_display(),
                row.delta,
                row.referencia,
                row.registrado_por_usuario.get_username()
                if row.registrado_por_usuario
                else (str(row.registrado_por) if row.registrado_por else "—"),
            )
            for row in registros.order_by("-creado_en")
        ]
    elif tipo == "stock_bajo":
        registros = Repuesto.objects.filter(activo=True, stock_actual__lte=F("stock_minimo"))
        columnas = ("SKU", "Repuesto", "Stock actual", "Stock mínimo", "Precio de referencia")
        filas = [
            (row.sku, row.nombre, row.stock_actual, row.stock_minimo, row.precio_referencia)
            for row in registros.order_by("sku")
        ]
    elif tipo == "boletas":
        registros = _period(
            Boleta.objects.select_related(
                "orden_servicio__cliente", "orden_servicio__vehiculo"
            ),
            "emitida_en",
            desde,
            hasta,
        )
        columnas = ("Folio interno", "Fecha", "Orden", "Cliente", "Vehículo", "Total facturado")
        filas = [
            (
                row.folio,
                timezone.localtime(row.emitida_en).strftime("%d-%m-%Y"),
                row.orden_servicio.numero,
                str(row.orden_servicio.cliente),
                row.orden_servicio.vehiculo.patente,
                row.total,
            )
            for row in registros.order_by("-emitida_en")
        ]
        total = sum((row[-1] for row in filas), Decimal("0.00"))
        nota = "Importe facturado mediante boletas internas; no representa pagos recibidos."
    else:
        raise PermissionDenied

    return {
        "columnas": columnas,
        "filas": filas,
        "total": total,
        "nota": nota,
        "cantidad": len(filas),
        "tipo": tipo,
    }
