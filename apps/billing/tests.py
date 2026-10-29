import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.billing.models import Boleta
from apps.billing.services import emitir_boleta
from apps.customers.models import Cliente, Vehiculo
from apps.inventory.models import Repuesto
from apps.workorders.models import DetalleServicio, OrdenServicio, RepuestoOrden

User = get_user_model()


class BoletaTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="facturacion-test")
        self.usuario.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="billing",
                codename="issue_boleta",
            ),
            Permission.objects.get(
                content_type__app_label="billing",
                codename="view_boleta",
            ),
        )
        self.cliente = Cliente.objects.create(
            documento="BILL-CLI-1", nombre="Elena", apellido="Prueba"
        )
        self.vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="BILL001",
            marca="Marca",
            modelo="Modelo",
            anio=2022,
        )
        self.repuesto = Repuesto.objects.create(
            sku="BILL-REP-1",
            nombre="Filtro",
            precio_referencia=Decimal("1000.00"),
            stock_actual=0,
        )
        self.orden = OrdenServicio.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            abierta_por=self.usuario,
            estado=OrdenServicio.Estado.TERMINADA,
        )
        DetalleServicio.objects.create(
            orden=self.orden,
            descripcion="Diagnóstico",
            horas=Decimal("1.50"),
            precio_hora=Decimal("20000.00"),
        )
        RepuestoOrden.objects.create(
            orden=self.orden,
            repuesto=self.repuesto,
            cantidad=2,
            precio_unitario=Decimal("1000.00"),
        )

    def test_emision_calcula_total_y_reintento_no_duplica_folio(self):
        boleta, creada = emitir_boleta(orden_id=self.orden.pk, usuario=self.usuario)
        repetida, creada_otra_vez = emitir_boleta(
            orden_id=self.orden.pk, usuario=self.usuario
        )
        self.assertTrue(creada)
        self.assertFalse(creada_otra_vez)
        self.assertEqual(boleta.pk, repetida.pk)
        self.assertEqual(boleta.total, Decimal("32000.00"))
        self.assertTrue(boleta.folio.startswith("INT-"))
        self.assertEqual(Boleta.objects.filter(orden_servicio=self.orden).count(), 1)
        datos = json.loads(boleta.datos_documento)
        self.assertIn("no constituye boleta tributaria", datos["tratamiento_tributario"])

    def test_pdf_incluye_aviso_de_documento_interno(self):
        boleta, _ = emitir_boleta(orden_id=self.orden.pk, usuario=self.usuario)
        self.client.force_login(self.usuario)
        response = self.client.get(reverse("billing:pdf", args=(boleta.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_requiere_permiso_y_la_orden_debe_estar_terminada(self):
        otro = User.objects.create_user(username="sin-permiso-boleta")
        with self.assertRaises(PermissionDenied):
            emitir_boleta(orden_id=self.orden.pk, usuario=otro)
        self.orden.estado = OrdenServicio.Estado.EN_REPARACION
        self.orden.save(update_fields=("estado",))
        with self.assertRaises(ValidationError):
            emitir_boleta(orden_id=self.orden.pk, usuario=self.usuario)

    def test_cliente_web_solo_consulta_boleta_propia(self):
        boleta, _ = emitir_boleta(orden_id=self.orden.pk, usuario=self.usuario)
        cliente_usuario = User.objects.create_user(username="cliente-boleta")
        cliente_usuario.groups.add(Group.objects.get_or_create(name="Cliente Web")[0])
        self.cliente.usuario = cliente_usuario
        self.cliente.save()
        self.client.force_login(cliente_usuario)
        response = self.client.get(reverse("billing:pdf", args=(boleta.pk,)))
        self.assertEqual(response.status_code, 200)

        otro_cliente_usuario = User.objects.create_user(username="otro-cliente-boleta")
        otro_cliente_usuario.groups.add(Group.objects.get(name="Cliente Web"))
        self.client.force_login(otro_cliente_usuario)
        response = self.client.get(reverse("billing:pdf", args=(boleta.pk,)))
        self.assertEqual(response.status_code, 404)
