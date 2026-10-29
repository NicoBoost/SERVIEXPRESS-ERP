import re
import uuid

from django import forms
from django.core.exceptions import ValidationError

from apps.bookings.models import ServicioAgendable
from apps.bookings.public_services import patente_canonica
from apps.customers.models import Cliente, Vehiculo


class SolicitudReservaPublicaForm(forms.Form):
    solicitud_id = forms.UUIDField(widget=forms.HiddenInput, required=False)
    servicio = forms.ModelChoiceField(
        queryset=ServicioAgendable.objects.none(),
        empty_label="Selecciona un servicio",
    )
    vehiculo = forms.ModelChoiceField(
        queryset=Vehiculo.objects.none(),
        required=False,
        empty_label="Selecciona un vehículo",
    )
    inicio = forms.DateTimeField(
        input_formats=("%Y-%m-%dT%H:%M",),
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "hidden"},
        ),
    )
    nombre = forms.CharField(max_length=100, required=False)
    apellido = forms.CharField(max_length=100, required=False)
    correo = forms.EmailField(required=False)
    telefono = forms.CharField(max_length=30, required=False)
    patente = forms.CharField(max_length=12, required=False)
    marca = forms.CharField(max_length=80, required=False)
    modelo = forms.CharField(max_length=80, required=False)
    anio = forms.IntegerField(min_value=1900, max_value=2100, required=False)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["solicitud_id"].initial = uuid.uuid4()
        self.fields["servicio"].queryset = ServicioAgendable.objects.filter(
            activo=True
        ).order_by("nombre")
        self.usuario_cliente = bool(
            user
            and user.is_authenticated
            and user.groups.filter(name="Cliente Web").exists()
            and getattr(user, "perfil_cliente", None)
        )
        self.cliente = getattr(user, "perfil_cliente", None) if self.usuario_cliente else None
        if self.usuario_cliente:
            self.fields["vehiculo"].queryset = Vehiculo.objects.filter(
                cliente=self.cliente,
                activo=True,
            ).order_by("patente")
            for name in (
                "nombre", "apellido", "correo", "telefono", "patente",
                "marca", "modelo", "anio",
            ):
                self.fields.pop(name)
        self.fields["vehiculo"].required = self.usuario_cliente
        attributes = {
            "nombre": {"autocomplete": "given-name", "placeholder": "Tu nombre"},
            "apellido": {"autocomplete": "family-name", "placeholder": "Tu apellido"},
            "correo": {"autocomplete": "email", "placeholder": "nombre@ejemplo.cl"},
            "telefono": {
                "type": "tel",
                "autocomplete": "tel",
                "placeholder": "+56 9 1234 5678",
            },
            "patente": {
                "autocomplete": "off",
                "placeholder": "AB1234",
                "autocapitalize": "characters",
            },
            "marca": {"placeholder": "Marca"},
            "modelo": {"placeholder": "Modelo"},
            "anio": {"placeholder": "2022"},
        }
        for field, attrs in attributes.items():
            if field in self.fields:
                self.fields[field].widget.attrs.update(attrs)
                self.fields[field].widget.attrs["required"] = True

    def clean_solicitud_id(self):
        return self.cleaned_data.get("solicitud_id") or uuid.uuid4()

    def clean_patente(self):
        patente = self.cleaned_data.get("patente", "")
        canonical = patente_canonica(patente)
        if not re.fullmatch(r"[A-Z0-9]{4,8}", canonical):
            raise ValidationError(
                "Ingresa una patente de 4 a 8 letras o números; puedes escribirla con guion o espacios."
            )
        return canonical

    def clean_telefono(self):
        telefono = self.cleaned_data.get("telefono", "").strip()
        digits = re.sub(r"\D", "", telefono)
        if not 8 <= len(digits) <= 15:
            raise ValidationError("Ingresa un teléfono de contacto válido.")
        return telefono

    def clean(self):
        data = super().clean()
        if self.usuario_cliente:
            return data
        for field in ("nombre", "apellido", "correo", "telefono", "patente", "marca", "modelo", "anio"):
            if not data.get(field):
                self.add_error(field, "Este campo es obligatorio.")
        return data

    def datos_invitado(self):
        return {
            field: self.cleaned_data[field]
            for field in (
                "servicio",
                "inicio",
                "nombre",
                "apellido",
                "correo",
                "telefono",
                "patente",
                "marca",
                "modelo",
                "anio",
            )
        }


class RevisarSolicitudPublicaForm(forms.Form):
    cliente = forms.ModelChoiceField(
        queryset=Cliente.objects.filter(activo=True),
        required=False,
        empty_label="Selecciona cliente existente",
    )
    crear_cliente = forms.BooleanField(required=False)
    documento = forms.CharField(max_length=20, required=False)
    inicio = forms.DateTimeField(
        input_formats=("%Y-%m-%dT%H:%M",),
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "step": "60"}),
    )

    def __init__(self, *args, solicitud, **kwargs):
        super().__init__(*args, **kwargs)
        self.solicitud = solicitud
        self.fields["inicio"].initial = solicitud.inicio.strftime("%Y-%m-%dT%H:%M")
        self.fields["cliente"].queryset = Cliente.objects.filter(activo=True).order_by(
            "apellido", "nombre"
        )

    def clean(self):
        data = super().clean()
        if data.get("crear_cliente"):
            if data.get("cliente"):
                self.add_error("cliente", "Elige un cliente existente o crea uno nuevo, no ambos.")
            if not data.get("documento", "").strip():
                self.add_error("documento", "El documento es obligatorio para crear el cliente.")
        elif not data.get("cliente"):
            self.add_error("cliente", "Selecciona un cliente o marca crear cliente.")
        return data

    def revisar(self, *, usuario):
        from apps.bookings.public_services import revisar_solicitud_publica

        return revisar_solicitud_publica(
            solicitud_id=self.solicitud.pk,
            usuario=usuario,
            cliente_id=self.cleaned_data["cliente"].pk
            if self.cleaned_data.get("cliente")
            else None,
            crear_cliente=self.cleaned_data["crear_cliente"],
            documento=self.cleaned_data.get("documento", ""),
            inicio=self.cleaned_data["inicio"],
        )
