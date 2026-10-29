from django.conf import settings
from django.db import models
from django.utils import timezone


class RegistroIntegridad(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)

    class Meta:
        db_table = "accounts_registro_integridad"
        verbose_name = "bloqueo de integridad de registros"


class RegistroCliente(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE_CORREO = "PENDIENTE_CORREO", "Pendiente de verificar correo"
        REVISION_PERSONAL = "REVISION_PERSONAL", "Pendiente de revisión del taller"
        COMPLETADO = "COMPLETADO", "Completado"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="registro_cliente",
    )
    rut = models.CharField(max_length=10, unique=True)
    telefono = models.CharField(max_length=30)
    consentimiento_en = models.DateTimeField()
    consentimiento_version = models.CharField(max_length=32)
    token_digest = models.CharField(max_length=64, blank=True)
    token_expira_en = models.DateTimeField(null=True, blank=True)
    correo_verificado_en = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(
        max_length=24,
        choices=Estado.choices,
        default=Estado.PENDIENTE_CORREO,
        db_index=True,
    )
    cliente = models.OneToOneField(
        "customers.Cliente",
        on_delete=models.PROTECT,
        related_name="registro_portal",
        null=True,
        blank=True,
    )
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="registros_cliente_revisados",
        null=True,
        blank=True,
    )
    revisado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_registro_cliente"
        ordering = ("-creado_en",)
        verbose_name = "registro de cliente"
        verbose_name_plural = "registros de clientes"
        permissions = [
            ("review_registrocliente", "Puede revisar registros de clientes"),
        ]

    def __str__(self):
        return f"{self.usuario.get_username()} — {self.get_estado_display()}"
