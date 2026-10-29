import uuid

from django import forms
from django.core.exceptions import ValidationError

from apps.bookings.models import Reserva
from apps.customers.models import Cliente, Vehiculo
from apps.staff.models import Empleado


class ReservaForm(forms.ModelForm):
    solicitud_id = forms.UUIDField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Reserva
        fields = (
            "cliente",
            "vehiculo",
            "mecanico",
            "inicio",
            "duracion_minutos",
            "servicio_solicitado",
            "observaciones",
        )
        widgets = {
            "inicio": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "observaciones": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user, instance=None, **kwargs):
        self.user = user
        super().__init__(*args, instance=instance, **kwargs)
        self.fields["solicitud_id"].initial = (
            instance.solicitud_id if instance else uuid.uuid4()
        )
        self.fields["cliente"].queryset = Cliente.objects.filter(activo=True)
        self.fields["vehiculo"].queryset = Vehiculo.objects.filter(activo=True)
        self.fields["mecanico"].queryset = Empleado.objects.filter(activo=True)
        self.fields["mecanico"].required = False
        self.is_customer = user.groups.filter(name="Cliente Web").exists()
        if self.is_customer:
            cliente = getattr(user, "perfil_cliente", None)
            if cliente is None:
                self.fields["vehiculo"].queryset = Vehiculo.objects.none()
            else:
                self.fields["vehiculo"].queryset = Vehiculo.objects.filter(
                    cliente=cliente, activo=True
                )
            self.fields.pop("cliente")
            self.fields.pop("mecanico")

    def clean_solicitud_id(self):
        return self.cleaned_data.get("solicitud_id") or uuid.uuid4()

    def clean(self):
        cleaned_data = super().clean()
        if self.is_customer:
            cliente = getattr(self.user, "perfil_cliente", None)
            if cliente is None:
                raise ValidationError("La cuenta no tiene un perfil de cliente asociado.")
            cleaned_data["cliente"] = cliente
            cleaned_data["mecanico"] = None
        vehiculo = cleaned_data.get("vehiculo")
        cliente = cleaned_data.get("cliente")
        if vehiculo and cliente and vehiculo.cliente_id != cliente.pk:
            self.add_error("vehiculo", "El vehículo no pertenece al cliente.")
        return cleaned_data
