from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import HorarioAtencion, Reserva, ServicioAgendable
from apps.bookings.public_services import horarios_disponibles
from apps.bookings.services import cancelar_reserva, confirmar_reserva, crear_reserva
from apps.customers.models import Cliente, Vehiculo
from apps.staff.models import Empleado

User = get_user_model()


def proximo_dia_habil():
    fecha = timezone.localtime(timezone.now()) + timedelta(days=7)
    while fecha.weekday() >= 5:
        fecha += timedelta(days=1)
    return fecha.replace(hour=10, minute=0, second=0, microsecond=0)


class SeedAgendaCommandTests(TestCase):
    def test_crea_configuracion_recurrente_y_ofrece_horas(self):
        call_command("seed_agenda", stdout=StringIO())

        mecanico = Empleado.objects.get(documento="SEED-AGENDA-001")
        self.assertTrue(mecanico.activo)
        self.assertTrue(mecanico.es_mecanico)

        servicios = ServicioAgendable.objects.filter(activo=True)
        self.assertEqual(servicios.count(), 3)
        self.assertEqual(
            set(servicios.values_list("duracion_minutos", flat=True)),
            {30, 45, 90},
        )
        self.assertTrue(
            all(servicio.mecanicos.filter(pk=mecanico.pk).exists() for servicio in servicios)
        )
        self.assertEqual(
            set(HorarioAtencion.objects.values_list("dia_semana", flat=True)),
            set(range(5)),
        )

        fecha = timezone.localdate() + timedelta(days=1)
        while fecha.weekday() >= 5:
            fecha += timedelta(days=1)
        servicio = servicios.get(nombre="Cambio de aceite")
        self.assertTrue(horarios_disponibles(servicio=servicio, fecha=fecha))

    def test_es_idempotente(self):
        call_command("seed_agenda", stdout=StringIO())
        call_command("seed_agenda", stdout=StringIO())

        self.assertEqual(Empleado.objects.filter(documento="SEED-AGENDA-001").count(), 1)
        self.assertEqual(ServicioAgendable.objects.count(), 3)
        self.assertEqual(HorarioAtencion.objects.count(), 5)


class ReservaServiceTests(TestCase):
    def setUp(self):
        self.operador = User.objects.create_user(username="operador-reserva")
        self.operador.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="add_reserva",
            ),
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="manage_all_reservas",
            ),
        )
        self.cliente = Cliente.objects.create(
            documento="CLI-001", nombre="Ana", apellido="Prueba"
        )
        self.vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="TEST001",
            marca="Marca",
            modelo="Modelo",
            anio=2020,
        )
        self.mecanico = Empleado.objects.create(
            documento="EMP-001", nombre="Mec", apellido="Prueba"
        )
        self.inicio = proximo_dia_habil()

    def datos_reserva(self, *, inicio=None):
        return {
            "cliente": self.cliente,
            "vehiculo": self.vehiculo,
            "mecanico": self.mecanico,
            "inicio": inicio or self.inicio,
            "duracion_minutos": 60,
            "servicio_solicitado": "Mantención",
            "observaciones": "",
        }

    def test_crea_reserva_y_reintento_con_misma_solicitud_es_idempotente(self):
        import uuid

        solicitud_id = uuid.uuid4()
        reserva, creada = crear_reserva(
            datos=self.datos_reserva(),
            usuario=self.operador,
            solicitud_id=solicitud_id,
        )
        repetida, creada_nuevamente = crear_reserva(
            datos=self.datos_reserva(),
            usuario=self.operador,
            solicitud_id=solicitud_id,
        )
        self.assertTrue(creada)
        self.assertFalse(creada_nuevamente)
        self.assertEqual(reserva.pk, repetida.pk)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_rechaza_solapamiento_y_permite_reserva_tras_cancelacion(self):
        primera, _ = crear_reserva(datos=self.datos_reserva(), usuario=self.operador)
        with self.assertRaises(ValidationError):
            crear_reserva(
                datos=self.datos_reserva(inicio=self.inicio + timedelta(minutes=30)),
                usuario=self.operador,
            )
        cancelar_reserva(reserva_id=primera.pk, usuario=self.operador)
        siguiente, _ = crear_reserva(
            datos=self.datos_reserva(inicio=self.inicio + timedelta(minutes=30)),
            usuario=self.operador,
        )
        self.assertEqual(siguiente.estado, Reserva.Estado.PENDIENTE)

    def test_mismo_vehiculo_no_puede_reservarse_con_otro_mecanico_al_mismo_tiempo(self):
        crear_reserva(datos=self.datos_reserva(), usuario=self.operador)
        otro_mecanico = Empleado.objects.create(
            documento="EMP-002", nombre="Otro", apellido="Mecánico"
        )
        datos = self.datos_reserva()
        datos["mecanico"] = otro_mecanico
        with self.assertRaises(ValidationError):
            crear_reserva(datos=datos, usuario=self.operador)

    def test_solo_se_confirma_una_reserva_pendiente(self):
        reserva, _ = crear_reserva(
            datos=self.datos_reserva(), usuario=self.operador
        )
        confirmar_reserva(reserva_id=reserva.pk, usuario=self.operador)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.Estado.CONFIRMADA)
        with self.assertRaises(ValidationError):
            confirmar_reserva(reserva_id=reserva.pk, usuario=self.operador)

    def test_reserva_cancelada_no_se_puede_cancelar_de_nuevo(self):
        usuario = User.objects.create_user(username="cliente-test")
        usuario.groups.add(Group.objects.create(name="Cliente Web"))
        self.cliente.usuario = usuario
        self.cliente.save()
        reserva, _ = crear_reserva(
            datos=self.datos_reserva(), usuario=self.operador
        )
        cancelar_reserva(reserva_id=reserva.pk, usuario=usuario)
        with self.assertRaises(ValidationError):
            cancelar_reserva(reserva_id=reserva.pk, usuario=usuario)

    def test_cliente_web_no_puede_cancelar_reserva_ajena(self):
        usuario = User.objects.create_user(username="cliente-otro")
        usuario.groups.add(Group.objects.create(name="Cliente Web"))
        reserva, _ = crear_reserva(
            datos=self.datos_reserva(), usuario=self.operador
        )
        with self.assertRaises(ValidationError):
            cancelar_reserva(reserva_id=reserva.pk, usuario=usuario)

    def test_cliente_web_solo_ve_sus_reservas(self):
        usuario = User.objects.create_user(username="cliente-web")
        usuario.groups.add(Group.objects.create(name="Cliente Web"))
        self.cliente.usuario = usuario
        self.cliente.save()
        otro = Cliente.objects.create(
            documento="CLI-002", nombre="Luis", apellido="Ajeno"
        )
        otro_vehiculo = Vehiculo.objects.create(
            cliente=otro,
            patente="AJENO01",
            marca="Marca",
            modelo="Modelo",
            anio=2019,
        )
        crear_reserva(datos=self.datos_reserva(), usuario=self.operador)
        crear_reserva(
            datos={
                "cliente": otro,
                "vehiculo": otro_vehiculo,
                "mecanico": None,
                "inicio": self.inicio + timedelta(days=7),
                "duracion_minutos": 60,
                "servicio_solicitado": "Revisión",
                "observaciones": "",
            },
            usuario=self.operador,
        )
        self.client.force_login(usuario)
        response = self.client.get(reverse("bookings:listar"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "TEST001")
        self.assertNotContains(response, "AJENO01")

    def test_recepcionista_puede_crear_reserva_desde_formulario(self):
        import uuid

        usuario = User.objects.create_user(username="recepcion-web")
        grupo = Group.objects.create(name="Recepcionista")
        usuario.groups.add(grupo)
        grupo.permissions.add(
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="manage_all_reservas",
            ),
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="add_reserva",
            ),
        )
        self.client.force_login(usuario)
        datos = {
            "cliente": self.cliente.pk,
            "vehiculo": self.vehiculo.pk,
            "mecanico": self.mecanico.pk,
            "inicio": self.inicio.strftime("%Y-%m-%dT%H:%M"),
            "duracion_minutos": 60,
            "servicio_solicitado": "Mantención",
            "observaciones": "",
            "solicitud_id": str(uuid.uuid4()),
        }
        response = self.client.post(reverse("bookings:crear"), datos)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 1)
