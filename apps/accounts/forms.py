import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from apps.accounts.rut import canonical_rut
from apps.bookings.public_services import patente_canonica
from apps.customers.models import Cliente, Vehiculo


class RegistroClienteForm(forms.Form):
    nombre = forms.CharField(max_length=100)
    apellido = forms.CharField(max_length=100)
    rut = forms.CharField(max_length=20, help_text="Ej.: 12.345.678-5")
    correo = forms.EmailField(max_length=254)
    telefono = forms.CharField(max_length=30)
    password = forms.CharField(
        widget=forms.PasswordInput,
        strip=False,
        label="Contraseña",
    )
    confirmar_password = forms.CharField(
        widget=forms.PasswordInput,
        strip=False,
        label="Repite la contraseña",
    )
    consentimiento = forms.BooleanField(
        label=(
            "Acepto que SERVIEXPRESS use estos datos para crear mi ficha de cliente, "
            "gestionar reservas y contactarme sobre mis servicios."
        )
    )

    def clean_nombre(self):
        return " ".join(self.cleaned_data["nombre"].split())

    def clean_apellido(self):
        return " ".join(self.cleaned_data["apellido"].split())

    def clean_rut(self):
        return canonical_rut(self.cleaned_data["rut"])

    def clean_correo(self):
        email = self.cleaned_data["correo"].strip().casefold()
        username_max_length = (
            get_user_model()._meta.get_field("username").max_length
        )
        if len(email) > username_max_length:
            raise ValidationError(
                "El correo es demasiado largo para usarlo como identificador de acceso."
            )
        return email

    def clean_telefono(self):
        phone = " ".join(self.cleaned_data["telefono"].split())
        digits = re.sub(r"\D", "", phone)
        if not 8 <= len(digits) <= 15:
            raise ValidationError("Ingresa un teléfono de contacto válido.")
        return phone

    def clean(self):
        data = super().clean()
        password = data.get("password")
        repeated = data.get("confirmar_password")
        if password and repeated and password != repeated:
            self.add_error("confirmar_password", "Las contraseñas no coinciden.")
        if password:
            User = get_user_model()
            candidate = User(
                username=data.get("correo", ""),
                email=data.get("correo", ""),
                first_name=data.get("nombre", ""),
                last_name=data.get("apellido", ""),
            )
            try:
                validate_password(password, user=candidate)
            except ValidationError as error:
                self.add_error("password", error)
        return data


class VehiculoClienteForm(forms.ModelForm):
    class Meta:
        model = Vehiculo
        fields = ("patente", "marca", "modelo", "anio")
        widgets = {
            "patente": forms.TextInput(
                attrs={
                    "autocomplete": "off",
                    "autocapitalize": "characters",
                    "placeholder": "AB1234",
                }
            ),
        }

    def clean_patente(self):
        value = patente_canonica(self.cleaned_data["patente"])
        if not re.fullmatch(r"[A-Z0-9]{4,8}", value):
            raise ValidationError("Ingresa una patente válida de 4 a 8 letras o números.")
        return value

    def clean_anio(self):
        year = self.cleaned_data["anio"]
        if year < 1900 or year > 2100:
            raise ValidationError("Ingresa un año válido.")
        return year


class DatosVehiculoForm(forms.ModelForm):
    class Meta:
        model = Vehiculo
        fields = ("marca", "modelo", "anio")

    def clean_anio(self):
        year = self.cleaned_data["anio"]
        if year < 1900 or year > 2100:
            raise ValidationError("Ingresa un año válido.")
        return year


class RevisarRegistroClienteForm(forms.Form):
    cliente = forms.ModelChoiceField(
        queryset=Cliente.objects.none(),
        empty_label="Selecciona la ficha que verificó el taller",
    )
    identidad_verificada = forms.BooleanField(
        label="Confirmo que el taller verificó la identidad del solicitante.",
    )

    def __init__(self, *args, registro, **kwargs):
        super().__init__(*args, **kwargs)
        self.registro = registro
        from apps.accounts.services import clientes_coincidentes_registro

        candidates = clientes_coincidentes_registro(
            rut=registro.rut,
            email=registro.usuario.email,
        )
        self.fields["cliente"].queryset = Cliente.objects.filter(
            pk__in=[client.pk for client in candidates],
            activo=True,
        ).order_by("apellido", "nombre")
