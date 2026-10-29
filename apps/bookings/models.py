import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import RegistroActivo


class ServicioAgendable(models.Model):
    nombre = models.CharField(max_length=120, unique=True)
    descripcion = models.CharField(max_length=300, blank=True)
    duracion_minutos = models.PositiveSmallIntegerField()
    activo = models.BooleanField(default=True)
    mecanicos = models.ManyToManyField(
        "staff.Empleado",
        related_name="servicios_agendables",
        blank=True,
    )

    class Meta:
        db_table = "bookings_servicio"
        ordering = ("nombre",)
        verbose_name = "servicio agendable"
        verbose_name_plural = "servicios agendables"
        constraints = [
            models.CheckConstraint(
                condition=Q(duracion_minutos__gt=0),
                name="book_serv_duracion_pos",
            ),
        ]

    def __str__(self):
        return self.nombre


class HorarioAtencion(models.Model):
    DIAS = (
        (0, "Lunes"),
        (1, "Martes"),
        (2, "Miércoles"),
        (3, "Jueves"),
        (4, "Viernes"),
    )

    dia_semana = models.PositiveSmallIntegerField(choices=DIAS, unique=True)
    apertura = models.TimeField()
    cierre = models.TimeField()
    intervalo_minutos = models.PositiveSmallIntegerField()
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "bookings_horario_atencion"
        ordering = ("dia_semana",)
        verbose_name = "horario de atención"
        verbose_name_plural = "horarios de atención"
        constraints = [
            models.CheckConstraint(
                condition=Q(cierre__gt=models.F("apertura")),
                name="book_horario_rango_valido",
            ),
            models.CheckConstraint(
                condition=Q(intervalo_minutos__gt=0),
                name="book_horario_intervalo_pos",
            ),
        ]

    def __str__(self):
        return f"{self.get_dia_semana_display()}: {self.apertura}–{self.cierre}"


class BloqueoAgenda(models.Model):
    inicio = models.DateTimeField(db_index=True)
    termino = models.DateTimeField()
    motivo = models.CharField(max_length=200)
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "bookings_bloqueo_agenda"
        ordering = ("inicio",)
        verbose_name = "bloqueo de agenda"
        verbose_name_plural = "bloqueos de agenda"
        constraints = [
            models.CheckConstraint(
                condition=Q(termino__gt=models.F("inicio")),
                name="book_bloqueo_rango_valido",
            ),
        ]

    def __str__(self):
        return f"{self.inicio:%Y-%m-%d %H:%M}: {self.motivo}"


class Feriado(models.Model):
    fecha = models.DateField(unique=True)
    descripcion = models.CharField(max_length=120)
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "bookings_feriado"
        ordering = ("fecha",)
        verbose_name = "feriado"
        verbose_name_plural = "feriados"

    def __str__(self):
        return f"{self.fecha}: {self.descripcion}"


class Reserva(RegistroActivo):
    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        CONFIRMADA = "CONFIRMADA", "Confirmada"
        EN_ATENCION = "EN_ATENCION", "En atención"
        COMPLETADA = "COMPLETADA", "Completada"
        CANCELADA = "CANCELADA", "Cancelada"

    solicitud_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    cliente = models.ForeignKey(
        "customers.Cliente",
        on_delete=models.PROTECT,
        related_name="reservas",
    )
    vehiculo = models.ForeignKey(
        "customers.Vehiculo",
        on_delete=models.PROTECT,
        related_name="reservas",
    )
    mecanico = models.ForeignKey(
        "staff.Empleado",
        on_delete=models.PROTECT,
        related_name="reservas",
        null=True,
        blank=True,
    )
    inicio = models.DateTimeField(db_index=True)
    duracion_minutos = models.PositiveSmallIntegerField(default=60)
    servicio_solicitado = models.CharField(max_length=200)
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
        db_index=True,
    )
    observaciones = models.CharField(max_length=1000, blank=True)

    class Meta:
        db_table = "bookings_reserva"
        ordering = ("inicio",)
        verbose_name = "reserva"
        verbose_name_plural = "reservas"
        permissions = [
            ("manage_all_reservas", "Puede gestionar todas las reservas"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(duracion_minutos__gt=0),
                name="book_res_duracion_pos",
            ),
        ]
        indexes = [
            models.Index(fields=("mecanico", "inicio", "estado"), name="book_res_mec_ini"),
            models.Index(fields=("cliente", "inicio"), name="book_res_cli_inicio"),
        ]

    @property
    def termino(self):
        from datetime import timedelta

        return self.inicio + timedelta(minutes=self.duracion_minutos)

    def clean(self):
        errors = {}
        if self.vehiculo_id and self.cliente_id:
            if self.vehiculo.cliente_id != self.cliente_id:
                errors["vehiculo"] = "El vehículo no pertenece al cliente seleccionado."
            if not self.vehiculo.activo:
                errors["vehiculo"] = "No se puede reservar un vehículo inactivo."
        if self.cliente_id and not self.cliente.activo:
            errors["cliente"] = "No se puede reservar para un cliente inactivo."
        if self.mecanico_id and not self.mecanico.activo:
            errors["mecanico"] = "El mecánico asignado está inactivo."
        if self.inicio and self.inicio <= timezone.now() and self._state.adding:
            errors["inicio"] = "La reserva debe comenzar en el futuro."
        if self.inicio and timezone.localtime(self.inicio).weekday() >= 5:
            errors["inicio"] = "Las reservas solo están disponibles en días hábiles."
        if self.inicio and Feriado.objects.filter(
            fecha=timezone.localtime(self.inicio).date(),
            activo=True,
        ).exists():
            errors["inicio"] = "No se pueden registrar reservas en un día feriado."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Reserva {self.pk or 'nueva'} — {self.vehiculo.patente} — {self.inicio:%Y-%m-%d %H:%M}"


class SolicitudReservaPublica(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE_REVISION = "PENDIENTE_REVISION", "Pendiente de revisión"
        RESERVA_CREADA = "RESERVA_CREADA", "Reserva creada"
        RECHAZADA = "RECHAZADA", "Rechazada"

    solicitud_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    servicio = models.ForeignKey(
        ServicioAgendable,
        on_delete=models.PROTECT,
        related_name="solicitudes_publicas",
    )
    inicio = models.DateTimeField(db_index=True)
    duracion_minutos = models.PositiveSmallIntegerField()
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    correo = models.EmailField()
    telefono = models.CharField(max_length=30)
    patente = models.CharField(max_length=12, db_index=True)
    marca = models.CharField(max_length=80)
    modelo = models.CharField(max_length=80)
    anio = models.PositiveSmallIntegerField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="solicitudes_reserva_publicas",
        null=True,
        blank=True,
    )
    mecanico = models.ForeignKey(
        "staff.Empleado",
        on_delete=models.PROTECT,
        related_name="solicitudes_reserva_publicas",
        null=True,
        blank=True,
    )
    estado = models.CharField(
        max_length=24,
        choices=Estado.choices,
        default=Estado.PENDIENTE_REVISION,
        db_index=True,
    )
    creada_en = models.DateTimeField(auto_now_add=True)
    reserva = models.OneToOneField(
        Reserva,
        on_delete=models.PROTECT,
        related_name="solicitud_publica",
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "bookings_solicitud_publica"
        ordering = ("inicio",)
        verbose_name = "solicitud pública de reserva"
        verbose_name_plural = "solicitudes públicas de reserva"
        permissions = [
            ("review_solicitudreservapublica", "Puede revisar solicitudes públicas de reserva"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(duracion_minutos__gt=0),
                name="book_solpub_duracion_pos",
            ),
        ]

    def __str__(self):
        return f"Solicitud {self.solicitud_id}"
