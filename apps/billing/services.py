import json
import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.utils import timezone

from apps.billing.models import Boleta
from apps.core.services.outbox import enqueue_audit_event
from apps.workorders.models import OrdenServicio


@transaction.atomic
def emitir_boleta(*, orden_id, usuario):
    if not usuario.has_perm("billing.issue_boleta"):
        raise PermissionDenied
    orden = (
        OrdenServicio.objects.select_for_update()
        .select_related("cliente", "vehiculo")
        .get(pk=orden_id)
    )
    existente = Boleta.objects.filter(orden_servicio=orden).first()
    if existente:
        return existente, False
    if orden.estado != OrdenServicio.Estado.TERMINADA:
        raise ValidationError("Solo se puede emitir un documento para una orden terminada.")

    servicios = [
        {
            "descripcion": detalle.descripcion,
            "cantidad": str(detalle.horas),
            "unidad": "horas",
            "precio_unitario": str(detalle.precio_hora),
            "subtotal": str(detalle.subtotal),
        }
        for detalle in orden.detalles_servicio.order_by("pk")
    ]
    repuestos = [
        {
            "descripcion": detalle.repuesto.nombre,
            "sku": detalle.repuesto.sku,
            "cantidad": detalle.cantidad,
            "unidad": "unidades",
            "precio_unitario": str(detalle.precio_unitario),
            "subtotal": str(detalle.subtotal),
        }
        for detalle in orden.detalles_repuesto.select_related("repuesto").order_by("pk")
    ]
    total = orden.total
    emitida_en = timezone.now()
    folio = f"INT-{uuid.uuid4().hex[:24].upper()}"
    snapshot = {
        "taller": "SERVIEXPRESS",
        "cliente": str(orden.cliente),
        "vehiculo": {
            "patente": orden.vehiculo.patente,
            "marca": orden.vehiculo.marca,
            "modelo": orden.vehiculo.modelo,
        },
        "orden": orden.numero,
        "fecha_emision": timezone.localtime(emitida_en).isoformat(),
        "servicios": servicios,
        "repuestos": repuestos,
        "total": str(total),
        "tratamiento_tributario": (
            "Documento interno; no constituye boleta tributaria ni DTE. "
            "Moneda e impuestos no configurados; no incluye determinación tributaria."
        ),
    }
    datos_documento = json.dumps(snapshot, ensure_ascii=False)
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER3.EMITIR_BOLETA",
                [orden.pk, folio, emitida_en, total, datos_documento],
            )
        boleta = Boleta.objects.get(orden_servicio=orden)
    else:
        boleta = Boleta.objects.create(
            orden_servicio=orden,
            folio=folio,
            tipo_documento="INTERNO",
            emitida_en=emitida_en,
            total=total,
            datos_documento=datos_documento,
        )
    enqueue_audit_event(
        action="billing.internal_document_issued",
        target_type="internal_document",
        target_id=boleta.pk,
        actor_user_id=usuario.pk,
        metadata={"order_id": orden.pk, "document_type": boleta.tipo_documento},
        dedupe_key=f"billing:internal-document:{boleta.pk}",
    )
    return boleta, True
