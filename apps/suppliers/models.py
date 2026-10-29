from django.db import models

from apps.core.models import RegistroActivo
from apps.core.text import normalizar_codigo


class Proveedor(RegistroActivo):
    documento = models.CharField(max_length=20, unique=True)
    razon_social = models.CharField(max_length=160)
    nombre_contacto = models.CharField(max_length=120, blank=True)
    correo = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    direccion = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "proveedores_proveedor"
        ordering = ("razon_social",)
        verbose_name = "proveedor"
        verbose_name_plural = "proveedores"

    def save(self, *args, **kwargs):
        self.documento = normalizar_codigo(self.documento)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.razon_social} ({self.documento})"
