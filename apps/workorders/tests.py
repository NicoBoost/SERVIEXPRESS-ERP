from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Reserva
from apps.customers.models import Cliente, Vehiculo
from apps.inventory.models import Repuesto
from apps.inventory.models import MovimientoInventario
from apps.staff.models import Empleado
from apps.workorders.models import DetalleServicio, OrdenServicio, RepuestoOrden
from apps.workorders.services import (
    abrir_orden,
    actualizar_orden,
    cambiar_estado_orden,
)

User = get_user_model()


class OrdenServicioTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="recepcion-test")
        self.usuario.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="workorders",
                codename="add_ordenservicio",
            ),
            Permission.objects.get(
                content_type__app_label="workorders",
                codename="manage_all_ordenservicio",
            ),
        )
        self.cliente = Cliente.objects.create(
            documento="OS-CLI-1", nombre="Ana", apellido="Prueba"
        )
        self.vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="OS-TEST1",
            marca="Marca",
            modelo="Modelo",
            anio=2020,
        )
        self.repuesto = Repuesto.objects.create(
            sku="REP-OS-1",
            nombre="Filtro",
            precio_referencia=Decimal("1250.00"),
            stock_actual=4,
        )

    def test_apertura_unica_por_reserva_y_calculo_de_total(self):
        inicio = timezone.now() + timedelta(days=8)
        reserva = Reserva.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            inicio=inicio,
            duracion_minutos=60,
            servicio_solicitado="Mantención",
        )
        datos = {
            "vehiculo": self.vehiculo,
            "reserva": reserva,
            "mecanico": None,
            "diagnostico": "",
            "trabajos_solicitados": "Mantención",
            "trabajos_realizados": "",
            "observaciones": "",
        }
        orden = abrir_orden(datos=datos, usuario=self.usuario)
        DetalleServicio.objects.create(
            orden=orden,
            descripcion="Mano de obra",
            horas=Decimal("1.50"),
            precio_hora=Decimal("20000.00"),
        )
        RepuestoOrden.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=2,
            precio_unitario=Decimal("1250.00"),
        )
        self.repuesto.refresh_from_db()
        self.assertEqual(orden.total, Decimal("32500.0000"))
        self.assertEqual(self.repuesto.stock_actual, 4)
        with self.assertRaises(ValidationError):
            abrir_orden(datos=datos, usuario=self.usuario)

    def test_transicion_de_estado_invalida_se_rechaza(self):
        orden = OrdenServicio.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            abierta_por=self.usuario,
        )
        with self.assertRaises(ValidationError):
            cambiar_estado_orden(
                orden_id=orden.pk,
                estado=OrdenServicio.Estado.ENTREGADA,
                usuario=self.usuario,
            )

    def test_orden_terminada_completa_reserva_y_no_permite_edicion(self):
        reserva = Reserva.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            inicio=timezone.now() + timedelta(days=8),
            duracion_minutos=60,
            servicio_solicitado="Mantención",
        )
        orden = abrir_orden(
            datos={
                "vehiculo": self.vehiculo,
                "reserva": reserva,
                "mecanico": None,
                "diagnostico": "Revisión",
                "trabajos_solicitados": "Mantención",
                "trabajos_realizados": "",
                "observaciones": "",
            },
            usuario=self.usuario,
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.DIAGNOSTICADA,
            usuario=self.usuario,
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.EN_REPARACION,
            usuario=self.usuario,
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.TERMINADA,
            usuario=self.usuario,
        )
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.Estado.COMPLETADA)
        with self.assertRaises(ValidationError):
            cambiar_estado_orden(
                orden_id=orden.pk,
                estado=OrdenServicio.Estado.ABIERTA,
                usuario=self.usuario,
            )

    def test_edicion_no_puede_cambiar_vehiculo_ni_reserva_asociada(self):
        reserva = Reserva.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            inicio=timezone.now() + timedelta(days=8),
            duracion_minutos=60,
            servicio_solicitado="Mantención",
        )
        orden = abrir_orden(
            datos={
                "vehiculo": self.vehiculo,
                "reserva": reserva,
                "mecanico": None,
                "diagnostico": "",
                "trabajos_solicitados": "Mantención",
                "trabajos_realizados": "",
                "observaciones": "",
            },
            usuario=self.usuario,
        )
        otro_vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="OS-TEST2",
            marca="Otra",
            modelo="Unidad",
            anio=2021,
        )
        otra_reserva = Reserva.objects.create(
            cliente=self.cliente,
            vehiculo=otro_vehiculo,
            inicio=timezone.now() + timedelta(days=9),
            duracion_minutos=60,
            servicio_solicitado="Revisión",
        )
        with self.assertRaises(ValidationError):
            actualizar_orden(
                orden_id=orden.pk,
                datos={"vehiculo": otro_vehiculo, "reserva": otra_reserva},
                usuario=self.usuario,
            )
        orden.refresh_from_db()
        reserva.refresh_from_db()
        self.assertEqual(orden.vehiculo_id, self.vehiculo.pk)
        self.assertEqual(orden.reserva_id, reserva.pk)
        self.assertEqual(reserva.estado, Reserva.Estado.EN_ATENCION)

    def orden_en_reparacion(self):
        orden = OrdenServicio.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            abierta_por=self.usuario,
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.DIAGNOSTICADA,
            usuario=self.usuario,
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.EN_REPARACION,
            usuario=self.usuario,
        )
        return orden

    def test_consumo_de_repuestos_al_terminar_orden_es_auditado_una_vez(self):
        orden = self.orden_en_reparacion()
        RepuestoOrden.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=2,
            precio_unitario=Decimal("1250.00"),
        )
        cambiar_estado_orden(
            orden_id=orden.pk,
            estado=OrdenServicio.Estado.TERMINADA,
            usuario=self.usuario,
        )
        self.repuesto.refresh_from_db()
        movimiento = MovimientoInventario.objects.get(repuesto_orden__orden=orden)
        self.assertEqual(self.repuesto.stock_actual, 2)
        self.assertEqual(movimiento.delta, -2)
        self.assertEqual(movimiento.registrado_por_usuario, self.usuario)

    def test_stock_insuficiente_revierte_consumos_y_no_finaliza_la_orden(self):
        orden = self.orden_en_reparacion()
        segundo = Repuesto.objects.create(
            sku="REP-OS-2",
            nombre="Bomba",
            precio_referencia=Decimal("1000.00"),
            stock_actual=0,
        )
        RepuestoOrden.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=1,
            precio_unitario=Decimal("1250.00"),
        )
        RepuestoOrden.objects.create(
            orden=orden,
            repuesto=segundo,
            cantidad=1,
            precio_unitario=Decimal("1000.00"),
        )
        with self.assertRaises(ValidationError):
            cambiar_estado_orden(
                orden_id=orden.pk,
                estado=OrdenServicio.Estado.TERMINADA,
                usuario=self.usuario,
            )
        orden.refresh_from_db()
        self.repuesto.refresh_from_db()
        self.assertEqual(orden.estado, OrdenServicio.Estado.EN_REPARACION)
        self.assertEqual(self.repuesto.stock_actual, 4)
        self.assertFalse(
            MovimientoInventario.objects.filter(repuesto_orden__orden=orden).exists()
        )

    def test_cliente_solo_ve_orden_propia_y_sin_diagnostico_interno(self):
        usuario_cliente = User.objects.create_user(username="cliente-orden")
        usuario_cliente.groups.add(Group.objects.create(name="Cliente Web"))
        self.cliente.usuario = usuario_cliente
        self.cliente.save()
        orden = OrdenServicio.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            abierta_por=self.usuario,
            diagnostico="DIAGNOSTICO-INTERNO-PRIVADO",
        )
        self.client.force_login(usuario_cliente)
        response = self.client.get(reverse("workorders:detalle", args=(orden.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "DIAGNOSTICO-INTERNO-PRIVADO")
        self.assertNotContains(response, "Total referencial")

    def test_recepcionista_puede_abrir_orden_desde_formulario(self):
        usuario = User.objects.create_user(username="recepcion-orden-web")
        grupo = Group.objects.create(name="Recepcionista")
        usuario.groups.add(grupo)
        grupo.permissions.add(
            Permission.objects.get(
                content_type__app_label="workorders",
                codename="add_ordenservicio",
            ),
            Permission.objects.get(
                content_type__app_label="workorders",
                codename="view_ordenservicio",
            ),
        )
        self.client.force_login(usuario)
        response = self.client.post(
            reverse("workorders:crear"),
            {
                "vehiculo": self.vehiculo.pk,
                "reserva": "",
                "mecanico": "",
                "diagnostico": "Revisión inicial",
                "trabajos_solicitados": "Mantención",
                "trabajos_realizados": "",
                "observaciones": "",
                "labor-TOTAL_FORMS": "1",
                "labor-INITIAL_FORMS": "0",
                "labor-MIN_NUM_FORMS": "0",
                "labor-MAX_NUM_FORMS": "1000",
                "parts-TOTAL_FORMS": "1",
                "parts-INITIAL_FORMS": "0",
                "parts-MIN_NUM_FORMS": "0",
                "parts-MAX_NUM_FORMS": "1000",
                "labor-0-descripcion": "Mano de obra",
                "labor-0-horas": "1.5",
                "labor-0-precio_hora": "20000.00",
                "parts-0-repuesto": self.repuesto.pk,
                "parts-0-cantidad": "2",
            },
        )
        self.assertEqual(response.status_code, 302)
        orden = OrdenServicio.objects.get()
        self.assertEqual(orden.total, Decimal("32500.0000"))
        self.repuesto.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 4)
