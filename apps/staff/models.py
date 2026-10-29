from django.conf import settings
from django.db import models

from apps.core.models import RegistroActivo
from apps.core.text import normalizar_codigo


class Empleado(RegistroActivo):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="perfil_empleado",
        null=True,
        blank=True,
    )
    documento = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    correo = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    cargo = models.CharField(max_length=100, blank=True)
    es_mecanico = models.BooleanField(default=False)

    class Meta:
        db_table = "staff_empleado"
        ordering = ("apellido", "nombre")
        verbose_name = "empleado"
        verbose_name_plural = "empleados"

    def save(self, *args, **kwargs):
        self.documento = normalizar_codigo(self.documento)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} {self.apellido} ({self.documento})"
