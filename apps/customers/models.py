from django.conf import settings
from django.db import models

from apps.core.models import RegistroActivo
from apps.core.text import normalizar_codigo


class Cliente(RegistroActivo):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="perfil_cliente",
        null=True,
        blank=True,
    )
    documento = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    correo = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    direccion = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "clientes_cliente"
        ordering = ("apellido", "nombre")
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def save(self, *args, **kwargs):
        self.documento = normalizar_codigo(self.documento)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} {self.apellido} ({self.documento})"


class Vehiculo(RegistroActivo):
    cliente = models.ForeignKey(
        Cliente, on_delete=models.PROTECT, related_name="vehiculos"
    )
    patente = models.CharField(max_length=12, unique=True)
    marca = models.CharField(max_length=80)
    modelo = models.CharField(max_length=80)
    anio = models.PositiveSmallIntegerField()
    vin = models.CharField(max_length=32, unique=True, null=True, blank=True)

    class Meta:
        db_table = "clientes_vehiculo"
        ordering = ("patente",)
        verbose_name = "vehículo"
        verbose_name_plural = "vehículos"

    def save(self, *args, **kwargs):
        self.patente = normalizar_codigo(self.patente)
        if self.vin:
            self.vin = normalizar_codigo(self.vin)
        else:
            self.vin = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patente} — {self.marca} {self.modelo}"
