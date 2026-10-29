from django import forms

from apps.core.text import normalizar_codigo
from apps.staff.models import Empleado


class EmpleadoForm(forms.ModelForm):
    class Meta:
        model = Empleado
        fields = (
            "documento",
            "nombre",
            "apellido",
            "correo",
            "telefono",
            "cargo",
            "es_mecanico",
            "activo",
        )

    def clean_documento(self):
        return normalizar_codigo(self.cleaned_data["documento"])
