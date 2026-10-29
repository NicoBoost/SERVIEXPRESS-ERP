from django import forms

from apps.core.text import normalizar_codigo
from apps.customers.models import Cliente, Vehiculo


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = (
            "documento",
            "nombre",
            "apellido",
            "correo",
            "telefono",
            "direccion",
            "activo",
        )

    def clean_documento(self):
        return normalizar_codigo(self.cleaned_data["documento"])


class VehiculoForm(forms.ModelForm):
    class Meta:
        model = Vehiculo
        fields = (
            "cliente",
            "patente",
            "marca",
            "modelo",
            "anio",
            "vin",
            "activo",
        )

    def clean_patente(self):
        return normalizar_codigo(self.cleaned_data["patente"])

    def clean_vin(self):
        vin = self.cleaned_data["vin"]
        return normalizar_codigo(vin) if vin else None
