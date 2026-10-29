import uuid

from django import forms
from django.forms import inlineformset_factory

from apps.inventory.models import Repuesto
from apps.purchasing.models import (
    DetalleOrdenCompra,
    OrdenCompra,
    RecepcionMercaderia,
)
from apps.suppliers.models import Proveedor


class OrdenCompraForm(forms.ModelForm):
    class Meta:
        model = OrdenCompra
        fields = ("proveedor", "observaciones")
        widgets = {"observaciones": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["proveedor"].queryset = Proveedor.objects.filter(activo=True)


class DetalleOrdenCompraForm(forms.ModelForm):
    class Meta:
        model = DetalleOrdenCompra
        fields = ("repuesto", "cantidad", "precio_unitario")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["repuesto"].queryset = Repuesto.objects.filter(activo=True)


DetalleOrdenCompraFormSet = inlineformset_factory(
    OrdenCompra,
    DetalleOrdenCompra,
    form=DetalleOrdenCompraForm,
    extra=1,
    can_delete=True,
)


class EstadoCompraForm(forms.Form):
    estado = forms.ChoiceField(choices=())

    def __init__(self, *args, orden, **kwargs):
        super().__init__(*args, **kwargs)
        if orden.estado == OrdenCompra.Estado.BORRADOR:
            choices = (
                (OrdenCompra.Estado.ENVIADA, "Enviar"),
                (OrdenCompra.Estado.CANCELADA, "Cancelar"),
            )
        elif orden.estado == OrdenCompra.Estado.ENVIADA:
            choices = ((OrdenCompra.Estado.CANCELADA, "Cancelar"),)
        else:
            choices = ()
        self.fields["estado"].choices = choices


class RecepcionForm(forms.Form):
    numero_documento = forms.CharField(max_length=60, label="Documento del proveedor")
    observaciones = forms.CharField(
        max_length=1000, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    solicitud_id = forms.UUIDField(
        initial=uuid.uuid4, widget=forms.HiddenInput
    )

    def __init__(self, *args, orden, **kwargs):
        super().__init__(*args, **kwargs)
        self.orden = orden
        recibidas = {
            detalle.pk: sum(
                recepcion.cantidad_recibida
                for recepcion in detalle.recepciones.select_related("recepcion").all()
                if recepcion.recepcion.estado != "ANULADA"
            )
            for detalle in orden.detalles.all()
        }
        self.lineas = []
        for detalle in orden.detalles.select_related("repuesto").order_by("pk"):
            restante = detalle.cantidad - recibidas[detalle.pk]
            self.fields[f"cantidad_{detalle.pk}"] = forms.IntegerField(
                min_value=0,
                max_value=max(restante, 0),
                initial=0,
                label=f"{detalle.repuesto.sku} — {detalle.repuesto.nombre}: recibidas",
            )
            self.fields[f"danada_{detalle.pk}"] = forms.IntegerField(
                min_value=0,
                max_value=max(restante, 0),
                initial=0,
                label="Unidades dañadas",
            )
            self.fields[f"observacion_{detalle.pk}"] = forms.CharField(
                max_length=500, required=False, label="Observaciones de esta línea"
            )
            self.lineas.append(
                {
                    "detalle": detalle,
                    "pendiente": restante,
                    "cantidad": self[f"cantidad_{detalle.pk}"],
                    "danada": self[f"danada_{detalle.pk}"],
                    "observacion": self[f"observacion_{detalle.pk}"],
                }
            )
        self.detalles = list(orden.detalles.order_by("pk"))

    def clean_numero_documento(self):
        return self.cleaned_data["numero_documento"].strip()

    def clean(self):
        cleaned_data = super().clean()
        solicitud_id = cleaned_data.get("solicitud_id")
        numero_documento = cleaned_data.get("numero_documento")
        if numero_documento and solicitud_id:
            existente = RecepcionMercaderia.objects.filter(
                numero_documento=numero_documento
            ).first()
            if existente and existente.solicitud_id != solicitud_id:
                self.add_error("numero_documento", "Ese documento ya fue registrado.")
        cantidad_total = 0
        for detalle in self.detalles:
            recibida = cleaned_data.get(f"cantidad_{detalle.pk}", 0)
            danada = cleaned_data.get(f"danada_{detalle.pk}", 0)
            if danada > recibida:
                self.add_error(
                    f"danada_{detalle.pk}",
                    "Las unidades dañadas no pueden superar las recibidas.",
                )
            cantidad_total += recibida
        if cantidad_total == 0:
            raise forms.ValidationError("Indica al menos una unidad recibida.")
        return cleaned_data

    def lineas_limpias(self):
        return [
            {
                "detalle_orden_id": detalle.pk,
                "cantidad_recibida": self.cleaned_data[f"cantidad_{detalle.pk}"],
                "cantidad_danada": self.cleaned_data[f"danada_{detalle.pk}"],
                "observaciones": self.cleaned_data[f"observacion_{detalle.pk}"],
            }
            for detalle in self.detalles
            if self.cleaned_data.get(f"cantidad_{detalle.pk}", 0) > 0
        ]
