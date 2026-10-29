import io
import json
from decimal import Decimal
from xml.sax.saxutils import escape

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.billing.models import Boleta
from apps.billing.services import emitir_boleta
from apps.workorders.models import OrdenServicio


class EmitirBoletaView(LoginRequiredMixin, View):
    def post(self, request, pk):
        orden = get_object_or_404(OrdenServicio, pk=pk)
        try:
            boleta, creada = emitir_boleta(orden_id=orden.pk, usuario=request.user)
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
            return redirect("workorders:detalle", pk=orden.pk)
        messages.success(
            request,
            "Boleta interna emitida." if creada else "La orden ya tiene una boleta interna.",
        )
        return redirect("billing:pdf", pk=boleta.pk)


class BoletaPdfView(LoginRequiredMixin, View):
    def get(self, request, pk):
        boletas = Boleta.objects.select_related(
            "orden_servicio__cliente",
            "orden_servicio__vehiculo",
        )
        if request.user.groups.filter(name="Cliente Web").exists():
            cliente = getattr(request.user, "perfil_cliente", None)
            boletas = boletas.filter(orden_servicio__cliente=cliente)
        elif not request.user.has_perm("billing.view_boleta"):
            raise PermissionDenied
        boleta = get_object_or_404(boletas, pk=pk)
        return self._render_pdf(boleta)

    @staticmethod
    def _render_pdf(boleta):
        snapshot = json.loads(boleta.datos_documento)
        if not {"orden", "cliente", "vehiculo", "servicios", "repuestos"} <= snapshot.keys():
            orden = boleta.orden_servicio
            snapshot = {
                "taller": "SERVIEXPRESS",
                "cliente": str(orden.cliente),
                "vehiculo": {
                    "patente": orden.vehiculo.patente,
                    "marca": orden.vehiculo.marca,
                    "modelo": orden.vehiculo.modelo,
                },
                "orden": orden.numero,
                "servicios": [
                    {
                        "descripcion": detalle.descripcion,
                        "cantidad": str(detalle.horas),
                        "unidad": "horas",
                        "precio_unitario": str(detalle.precio_hora),
                        "subtotal": str(detalle.subtotal),
                    }
                    for detalle in orden.detalles_servicio.all()
                ],
                "repuestos": [
                    {
                        "descripcion": detalle.repuesto.nombre,
                        "sku": detalle.repuesto.sku,
                        "cantidad": detalle.cantidad,
                        "unidad": "unidades",
                        "precio_unitario": str(detalle.precio_unitario),
                        "subtotal": str(detalle.subtotal),
                    }
                    for detalle in orden.detalles_repuesto.select_related("repuesto")
                ],
                "tratamiento_tributario": (
                    "Documento interno; no constituye boleta tributaria ni DTE. "
                    "Moneda e impuestos no configurados; no incluye determinación tributaria."
                ),
            }
        output = io.BytesIO()
        document = SimpleDocTemplate(
            output,
            pagesize=letter,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Documento interno {boleta.folio}",
        )
        styles = getSampleStyleSheet()
        story = [
            Paragraph("SERVIEXPRESS — DOCUMENTO INTERNO", styles["Title"]),
            Paragraph(
                "<b>NO ES BOLETA TRIBUTARIA NI DOCUMENTO TRIBUTARIO ELECTRÓNICO</b>",
                styles["Heading3"],
            ),
            Paragraph(f"Folio interno: {escape(boleta.folio)}", styles["Normal"]),
            Paragraph(
                f"Emitida: {boleta.emitida_en:%d-%m-%Y %H:%M}",
                styles["Normal"],
            ),
            Paragraph(f"Orden de servicio: {escape(snapshot['orden'])}", styles["Normal"]),
            Paragraph(f"Cliente: {escape(snapshot['cliente'])}", styles["Normal"]),
            Paragraph(
                "Vehículo: "
                f"{escape(snapshot['vehiculo']['patente'])} · "
                f"{escape(snapshot['vehiculo']['marca'])} "
                f"{escape(snapshot['vehiculo']['modelo'])}",
                styles["Normal"],
            ),
            Spacer(1, 8 * mm),
        ]
        rows = [["Detalle", "Cantidad", "Precio unitario", "Subtotal"]]
        for detail in snapshot["servicios"] + snapshot["repuestos"]:
            rows.append(
                [
                    escape(detail["descripcion"]),
                    f"{detail['cantidad']} {detail['unidad']}",
                    f"{Decimal(detail['precio_unitario']):,.2f}",
                    f"{Decimal(detail['subtotal']):,.2f}",
                ]
            )
        table = Table(rows, colWidths=(83 * mm, 28 * mm, 34 * mm, 34 * mm), repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#c62828")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend(
            [
                table,
                Spacer(1, 5 * mm),
                Paragraph(f"<b>Total interno: {boleta.total:,.2f}</b>", styles["Heading2"]),
                Spacer(1, 4 * mm),
                Paragraph(escape(snapshot["tratamiento_tributario"]), styles["Italic"]),
                Paragraph(
                    "Este comprobante no acredita pago ni reemplaza un documento "
                    "tributario autorizado.",
                    styles["Italic"],
                ),
            ]
        )
        document.build(story)
        response = HttpResponse(output.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'inline; filename="boleta-interna-{boleta.folio}.pdf"'
        )
        return response
