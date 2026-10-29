from django import forms

from apps.bookings.models import Reserva
from apps.purchasing.models import OrdenCompra
from apps.staff.models import Empleado
from apps.suppliers.models import Proveedor
from apps.workorders.models import OrdenServicio


class ReporteForm(forms.Form):
    TIPO_CHOICES = (
        ("ordenes", "Órdenes de servicio"),
        ("reservas", "Reservas"),
        ("compras", "Compras por proveedor"),
        ("recepciones", "Recepciones"),
        ("movimientos", "Movimientos de inventario"),
        ("stock_bajo", "Repuestos con stock bajo"),
        ("boletas", "Boletas internas / importes facturados"),
    )
    tipo = forms.ChoiceField(choices=TIPO_CHOICES)
    desde = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    hasta = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    estado = forms.ChoiceField(choices=(("", "Todos los estados"),), required=False)
    proveedor = forms.ModelChoiceField(
        queryset=Proveedor.objects.filter(activo=True),
        required=False,
        empty_label="Todos los proveedores",
    )
    mecanico = forms.ModelChoiceField(
        queryset=Empleado.objects.filter(activo=True),
        required=False,
        empty_label="Todos los mecánicos",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        estados = {}
        for choices in (
            OrdenServicio.Estado.choices,
            Reserva.Estado.choices,
            OrdenCompra.Estado.choices,
        ):
            estados.update(choices)
        self.fields["estado"].choices = (
            ("", "Todos los estados"),
            *estados.items(),
        )

    def clean(self):
        cleaned_data = super().clean()
        desde = cleaned_data.get("desde")
        hasta = cleaned_data.get("hasta")
        if desde and hasta and desde > hasta:
            raise forms.ValidationError("La fecha inicial debe ser anterior a la fecha final.")
        return cleaned_data

    def clean_estado(self):
        estado = self.cleaned_data["estado"]
        allowed = {
            "ordenes": set(OrdenServicio.Estado.values),
            "reservas": set(Reserva.Estado.values),
            "compras": set(OrdenCompra.Estado.values),
        }.get(self.data.get("tipo"), set())
        if estado and estado not in allowed:
            raise forms.ValidationError("El estado no es válido para este reporte.")
        return estado
