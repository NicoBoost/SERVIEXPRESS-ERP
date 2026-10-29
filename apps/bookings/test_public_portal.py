import uuid
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import (
    BloqueoAgenda,
    Feriado,
    HorarioAtencion,
    Reserva,
    ServicioAgendable,
    SolicitudReservaPublica,
)
from apps.bookings.public_services import crear_solicitud_invitado
from apps.customers.models import Cliente, Vehiculo
from apps.staff.models import Empleado


User = get_user_model()


def proximo_dia_habil():
    fecha = timezone.localdate() + timedelta(days=7)
    while fecha.weekday() >= 5:
        fecha += timedelta(days=1)
    return fecha


class PortalReservaPublicaTests(TestCase):
    def setUp(self):
        self.mecanico = Empleado.objects.create(
            documento="MEC-PORTAL-1",
            nombre="Mara",
            apellido="Mecánica",
            activo=True,
            es_mecanico=True,
        )
        self.servicio = ServicioAgendable.objects.create(
            nombre="Mantención programada",
            descripcion="Revisión general del vehículo.",
            duracion_minutos=60,
        )
        self.servicio.mecanicos.add(self.mecanico)
        for day in range(5):
            HorarioAtencion.objects.create(
                dia_semana=day,
                apertura=time(8, 0),
                cierre=time(17, 0),
                intervalo_minutos=30,
            )
        self.fecha = proximo_dia_habil()
        self.inicio = timezone.make_aware(
            datetime.combine(self.fecha, time(10, 0)),
            timezone.get_current_timezone(),
        )
        self.cliente = Cliente.objects.create(
            documento="CLI-PORTAL-1",
            nombre="Ana",
            apellido="Pérez",
            correo="ana@example.cl",
            telefono="+56 9 1111 2222",
        )
        self.vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="AB1234",
            marca="Marca",
            modelo="Modelo",
            anio=2022,
        )
        self.user_cliente = User.objects.create_user(
            username="cliente-portal",
            password="secure-test-pass",
        )
        self.user_cliente.groups.add(Group.objects.create(name="Cliente Web"))
        self.cliente.usuario = self.user_cliente
        self.cliente.save()
        self.staff = User.objects.create_user(username="revisora-portal")
        self.staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="review_solicitudreservapublica",
            )
        )

    def datos_invitado(self, **overrides):
        datos = {
            "servicio": str(self.servicio.pk),
            "inicio": self.inicio.strftime("%Y-%m-%dT%H:%M"),
            "nombre": "Luis",
            "apellido": "Invitado",
            "correo": "luis@example.cl",
            "telefono": "+56 9 1234 5678",
            "patente": "XY-9876",
            "marca": "Otra",
            "modelo": "Auto",
            "anio": "2021",
            "solicitud_id": str(uuid.uuid4()),
        }
        datos.update(overrides)
        return datos

    def test_portal_y_disponibilidad_son_publicos_y_no_revelan_datos_de_clientes(self):
        response = self.client.get(reverse("public_booking:portal"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Reserva una hora para tu vehículo")
        self.assertContains(response, 'href="/static/css/booking-portal.css"')
        self.assertContains(response, 'src="/static/js/booking-portal.js"')

        response = self.client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": self.fecha.isoformat(),
                "patente": "XY-9876",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("10:00", [slot["label"] for slot in response.json()["slots"]])
        self.assertNotIn("Ana", response.content.decode())
        self.assertNotIn("ana@example.cl", response.content.decode())

    def test_invitado_envia_solicitud_sin_crear_cliente_ni_cuenta(self):
        response = self.client.post(
            reverse("public_booking:portal"),
            self.datos_invitado(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Solicitud recibida")
        solicitud = SolicitudReservaPublica.objects.get()
        self.assertEqual(solicitud.patente, "XY9876")
        self.assertEqual(solicitud.estado, SolicitudReservaPublica.Estado.PENDIENTE_REVISION)
        self.assertIsNone(solicitud.usuario_id)
        self.assertIsNone(solicitud.reserva_id)
        self.assertEqual(Cliente.objects.count(), 1)

    def test_reenvio_de_misma_solicitud_no_duplica_solicitud(self):
        data = self.datos_invitado()
        first = self.client.post(reverse("public_booking:portal"), data)
        repeated = self.client.post(reverse("public_booking:portal"), data)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(SolicitudReservaPublica.objects.count(), 1)

    def test_solicitud_publica_y_consulta_de_horas_exigen_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get(reverse("public_booking:portal"))
        csrf = response.cookies["csrftoken"].value
        denied = client.post(reverse("public_booking:disponibilidad"), {
            "servicio": self.servicio.pk,
            "fecha": self.fecha.isoformat(),
            "patente": "XY9876",
        })
        self.assertEqual(denied.status_code, 403)
        accepted = client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": self.fecha.isoformat(),
                "patente": "XY9876",
            },
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(accepted.status_code, 200)

    def test_no_ofrece_feriados_bloqueos_ni_horas_fuera_del_intervalo(self):
        Feriado.objects.create(fecha=self.fecha, descripcion="Cierre")
        response = self.client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": self.fecha.isoformat(),
                "patente": "XY9876",
            },
        )
        self.assertEqual(response.json()["slots"], [])

        siguiente = self.fecha + timedelta(days=1)
        while siguiente.weekday() >= 5:
            siguiente += timedelta(days=1)
        BloqueoAgenda.objects.create(
            inicio=timezone.make_aware(
                datetime.combine(siguiente, time(10, 0)),
                timezone.get_current_timezone(),
            ),
            termino=timezone.make_aware(
                datetime.combine(siguiente, time(11, 0)),
                timezone.get_current_timezone(),
            ),
            motivo="Bloqueo de prueba",
        )
        response = self.client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": siguiente.isoformat(),
                "patente": "XY9876",
            },
        )
        self.assertNotIn("10:00", [slot["label"] for slot in response.json()["slots"]])

        invalid_time = timezone.make_aware(
            datetime.combine(siguiente, time(11, 15)),
            timezone.get_current_timezone(),
        )
        response = self.client.post(
            reverse("public_booking:portal"),
            self.datos_invitado(
                inicio=invalid_time.strftime("%Y-%m-%dT%H:%M"),
                solicitud_id=str(uuid.uuid4()),
            ),
        )
        self.assertContains(response, "ya no está disponible")
        self.assertEqual(SolicitudReservaPublica.objects.count(), 0)

    def test_campos_de_contacto_y_vehiculo_son_obligatorios_para_invitado(self):
        datos = self.datos_invitado()
        datos.pop("telefono")
        datos.pop("patente")
        response = self.client.post(reverse("public_booking:portal"), datos)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Este campo es obligatorio.")
        self.assertEqual(SolicitudReservaPublica.objects.count(), 0)

    def test_cliente_registrado_solo_reserva_un_vehiculo_propio(self):
        otro_cliente = Cliente.objects.create(
            documento="CLI-PORTAL-2",
            nombre="Otro",
            apellido="Dueño",
        )
        otro_vehiculo = Vehiculo.objects.create(
            cliente=otro_cliente,
            patente="ZZ1122",
            marca="Marca",
            modelo="Ajeno",
            anio=2020,
        )
        self.client.force_login(self.user_cliente)
        response = self.client.get(reverse("public_booking:portal"))
        self.assertContains(response, self.vehiculo.patente)
        self.assertNotContains(response, otro_vehiculo.patente)

        data = {
            "servicio": self.servicio.pk,
            "vehiculo": self.vehiculo.pk,
            "inicio": self.inicio.strftime("%Y-%m-%dT%H:%M"),
            "solicitud_id": str(uuid.uuid4()),
        }
        response = self.client.post(reverse("public_booking:portal"), data)
        self.assertEqual(response.status_code, 302)
        reserva = Reserva.objects.get()
        self.assertEqual(reserva.cliente_id, self.cliente.pk)
        self.assertEqual(reserva.vehiculo_id, self.vehiculo.pk)
        self.assertEqual(reserva.mecanico_id, self.mecanico.pk)

        data["vehiculo"] = otro_vehiculo.pk
        data["inicio"] = (self.inicio + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(reverse("public_booking:portal"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_horario_ocupado_se_oculta_y_se_rechaza_en_el_servidor(self):
        Reserva.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            mecanico=self.mecanico,
            inicio=self.inicio,
            duracion_minutos=60,
            servicio_solicitado=self.servicio.nombre,
            estado=Reserva.Estado.CONFIRMADA,
        )
        response = self.client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": self.fecha.isoformat(),
                "patente": "XY9876",
            },
        )
        self.assertNotIn("10:00", [slot["label"] for slot in response.json()["slots"]])

        response = self.client.post(
            reverse("public_booking:portal"),
            self.datos_invitado(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ya no está disponible")
        self.assertEqual(SolicitudReservaPublica.objects.count(), 0)

    def test_personal_vincula_solicitud_a_cliente_y_vehiculo_coincidentes(self):
        solicitud, _ = crear_solicitud_invitado(
            datos={
                "servicio": self.servicio,
                "inicio": self.inicio,
                "nombre": "  ANA ",
                "apellido": " PÉREZ ",
                "correo": " ANA@example.cl ",
                "telefono": "+56 9 1111 2222",
                "patente": "AB-1234",
                "marca": "Marca",
                "modelo": "Modelo",
                "anio": 2022,
            }
        )
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse("bookings:revisar_solicitud_publica", args=(solicitud.pk,))
        )
        self.assertContains(response, "Posibles coincidencias")
        response = self.client.post(
            reverse("bookings:revisar_solicitud_publica", args=(solicitud.pk,)),
            {
                "accion": "crear_reserva",
                "cliente": self.cliente.pk,
                "inicio": self.inicio.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        self.assertEqual(response.status_code, 302)
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudReservaPublica.Estado.RESERVA_CREADA)
        self.assertEqual(solicitud.reserva.vehiculo_id, self.vehiculo.pk)
        self.assertEqual(Cliente.objects.count(), 1)

    def test_solicitud_publica_pendiente_ocupa_el_mecanico_hasta_resolverse(self):
        solicitud, _ = crear_solicitud_invitado(
            datos={
                "servicio": self.servicio,
                "inicio": self.inicio,
                "nombre": "Luis",
                "apellido": "Invitado",
                "correo": "luis@example.cl",
                "telefono": "+56 9 1234 5678",
                "patente": "XY9876",
                "marca": "Otra",
                "modelo": "Auto",
                "anio": 2021,
            }
        )
        self.assertEqual(solicitud.mecanico_id, self.mecanico.pk)
        response = self.client.post(
            reverse("public_booking:disponibilidad"),
            {
                "servicio": self.servicio.pk,
                "fecha": self.fecha.isoformat(),
                "patente": "MN7654",
            },
        )
        self.assertNotIn("10:00", [slot["label"] for slot in response.json()["slots"]])

    def test_ruta_de_revision_exige_permiso_interno(self):
        solicitud, _ = crear_solicitud_invitado(
            datos={
                "servicio": self.servicio,
                "inicio": self.inicio,
                "nombre": "Luis",
                "apellido": "Invitado",
                "correo": "luis@example.cl",
                "telefono": "+56 9 1234 5678",
                "patente": "XY9876",
                "marca": "Otra",
                "modelo": "Auto",
                "anio": 2021,
            }
        )
        response = self.client.get(
            reverse("bookings:revisar_solicitud_publica", args=(solicitud.pk,))
        )
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user_cliente)
        response = self.client.get(
            reverse("bookings:revisar_solicitud_publica", args=(solicitud.pk,))
        )
        self.assertEqual(response.status_code, 403)
