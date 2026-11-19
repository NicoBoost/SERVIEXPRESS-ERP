from decimal import Decimal
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.customers.models import Cliente, Vehiculo
from apps.inventory.models import Repuesto
from apps.reports.services import construir_reporte
from apps.workorders.models import OrdenServicio

User = get_user_model()


class ReportesTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="reportes-test")
        self.usuario.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="inventory",
                codename="view_operational_reports",
            )
        )
        self.cliente = Cliente.objects.create(
            documento="REP-CLI-1", nombre="Marco", apellido="Prueba"
        )
        self.vehiculo = Vehiculo.objects.create(
            cliente=self.cliente,
            patente="REP001",
            marca="Marca",
            modelo="Modelo",
            anio=2020,
        )
        self.orden = OrdenServicio.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo,
            abierta_por=self.usuario,
        )
        self.repuesto = Repuesto.objects.create(
            sku="REP-LOW-1",
            nombre="Filtro",
            precio_referencia=Decimal("1000.00"),
            stock_actual=1,
            stock_minimo=2,
        )

    def test_reporte_ordenes_respeta_filtro_estado(self):
        reporte = construir_reporte(
            usuario=self.usuario,
            filtros={
                "tipo": "ordenes",
                "desde": None,
                "hasta": None,
                "estado": OrdenServicio.Estado.ABIERTA,
                "proveedor": None,
                "mecanico": None,
            },
        )
        self.assertEqual(reporte["cantidad"], 1)
        self.assertEqual(reporte["filas"][0][0], self.orden.numero)

    def test_reporte_ordenes_filtra_por_periodo(self):
        mañana = timezone.localdate() + timedelta(days=1)
        reporte = construir_reporte(
            usuario=self.usuario,
            filtros={
                "tipo": "ordenes",
                "desde": mañana,
                "hasta": mañana,
                "estado": "",
                "proveedor": None,
                "mecanico": None,
            },
        )
        self.assertEqual(reporte["cantidad"], 0)

    def test_reporte_stock_bajo_y_exportacion_csv(self):
        self.client.force_login(self.usuario)
        Repuesto.objects.create(
            sku="REP-AT-MIN",
            nombre="Filtro justo en mínimo",
            precio_referencia=Decimal("1000.00"),
            stock_actual=2,
            stock_minimo=2,
        )
        response = self.client.get(reverse("reports:listar"), {"tipo": "stock_bajo"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "REP-LOW-1")
        self.assertNotContains(response, "REP-AT-MIN")
        response = self.client.get(
            reverse("reports:listar"),
            {"tipo": "stock_bajo", "formato": "csv"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn(b"REP-LOW-1", response.content)
        self.assertNotIn(b"REP-AT-MIN", response.content)

    def test_reporte_financiero_requiere_permiso_especifico(self):
        with self.assertRaises(PermissionDenied):
            construir_reporte(
                usuario=self.usuario,
                filtros={
                    "tipo": "boletas",
                    "desde": None,
                    "hasta": None,
                    "estado": "",
                    "proveedor": None,
                    "mecanico": None,
                },
            )
