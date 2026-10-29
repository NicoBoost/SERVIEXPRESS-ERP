from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory

from apps.bookings.models import Reserva
from apps.customers.models import Vehiculo
from apps.inventory.models import Repuesto
from apps.staff.models import Empleado
from apps.workorders.models import DetalleServicio, OrdenServicio, RepuestoOrden


class OrdenServicioForm(forms.ModelForm):
    class Meta:
        model = OrdenServicio
        fields = (
            "vehiculo",
            "reserva",
            "mecanico",
            "diagnostico",
            "trabajos_solicitados",
            "trabajos_realizados",
            "observaciones",
        )
        widgets = {
            "diagnostico": forms.Textarea(attrs={"rows": 3}),
            "trabajos_solicitados": forms.Textarea(attrs={"rows": 3}),
            "trabajos_realizados": forms.Textarea(attrs={"rows": 3}),
            "observaciones": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        vehiculos = Vehiculo.objects.filter(activo=True)
        reservas = Reserva.objects.filter(
            estado__in=(Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA)
        )
        if self.instance.pk:
            vehiculos = vehiculos | Vehiculo.objects.filter(pk=self.instance.vehiculo_id)
            if self.instance.reserva_id:
                reservas = reservas | Reserva.objects.filter(pk=self.instance.reserva_id)
            for field in ("vehiculo", "reserva"):
                self.fields[field].disabled = True
        self.fields["vehiculo"].queryset = vehiculos.select_related("cliente")
        self.fields["reserva"].queryset = reservas
        self.fields["reserva"].required = False
        self.fields["mecanico"].queryset = Empleado.objects.filter(activo=True)
        self.fields["mecanico"].required = False
        is_manager = user and user.has_perm("workorders.manage_all_ordenservicio")
        if user and user.groups.filter(name="Mecánico").exists() and not is_manager:
            for field in ("vehiculo", "reserva", "mecanico", "trabajos_solicitados"):
                self.fields.pop(field)


class DetalleServicioForm(forms.ModelForm):
    class Meta:
        model = DetalleServicio
        fields = ("descripcion", "horas", "precio_hora")


class RepuestoOrdenForm(forms.ModelForm):
    class Meta:
        model = RepuestoOrden
        fields = ("repuesto", "cantidad")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["repuesto"].queryset = Repuesto.objects.filter(activo=True)


DetalleServicioFormSet = inlineformset_factory(
    OrdenServicio,
    DetalleServicio,
    form=DetalleServicioForm,
    extra=1,
    can_delete=True,
)
RepuestoOrdenFormSet = inlineformset_factory(
    OrdenServicio,
    RepuestoOrden,
    form=RepuestoOrdenForm,
    extra=1,
    can_delete=True,
)
