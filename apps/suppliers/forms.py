from django import forms

from apps.core.text import normalizar_codigo
from apps.suppliers.models import Proveedor


class ProveedorForm(forms.ModelForm):
    class Meta:
        model = Proveedor
        fields = (
            "documento",
            "razon_social",
            "nombre_contacto",
            "correo",
            "telefono",
            "direccion",
            "activo",
        )

    def clean_documento(self):
        return normalizar_codigo(self.cleaned_data["documento"])
