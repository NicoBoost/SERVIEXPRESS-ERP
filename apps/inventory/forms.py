from django import forms
from django.core.exceptions import ValidationError

from apps.core.text import normalizar_codigo
from apps.inventory.models import MovimientoInventario, Repuesto
from apps.inventory.services import validar_ajuste


class RepuestoForm(forms.ModelForm):
    class Meta:
        model = Repuesto
        fields = (
            "sku",
            "nombre",
            "descripcion",
            "precio_referencia",
            "stock_minimo",
            "activo",
        )

    def clean_sku(self):
        return normalizar_codigo(self.cleaned_data["sku"])


class AjusteStockForm(forms.Form):
    repuesto = forms.ModelChoiceField(
        queryset=Repuesto.objects.filter(activo=True),
        label="Repuesto",
    )
    tipo = forms.ChoiceField(
        choices=MovimientoInventario.Tipo.choices,
        label="Movimiento",
    )
    delta = forms.IntegerField(
        label="Cambio de stock",
        help_text="Entrada: positivo. Salida: negativo. Ajuste: positivo o negativo.",
    )
    referencia = forms.CharField(max_length=100, required=False)
    observacion = forms.CharField(max_length=500, required=True)

    def clean(self):
        cleaned_data = super().clean()
        tipo = cleaned_data.get("tipo")
        delta = cleaned_data.get("delta")
        if tipo is not None and delta is not None:
            try:
                validar_ajuste(tipo, delta)
            except ValidationError as error:
                self.add_error("delta", error)
        return cleaned_data
