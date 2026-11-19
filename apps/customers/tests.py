from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from apps.core.text import normalizar_codigo
from apps.customers.forms import ClienteForm
from apps.customers.models import Cliente, Vehiculo


class NormalizacionClienteTests(SimpleTestCase):
    def test_documento_se_recorta_y_normaliza(self):
        self.assertEqual(normalizar_codigo("  12.345-k  "), "12.345-K")

    def test_formulario_no_permite_vincular_cuentas_de_usuario(self):
        self.assertNotIn("usuario", ClienteForm().fields)


class SeedVehiculosCommandTests(TestCase):
    def test_crea_vehiculo_activo_para_el_primer_usuario_y_es_idempotente(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="usuario-demo",
            first_name="Usuario",
            last_name="Demo",
            email="usuario@example.test",
        )

        call_command("seed_vehiculos", stdout=StringIO())
        call_command("seed_vehiculos", stdout=StringIO())

        client = Cliente.objects.get(usuario=user)
        vehicle = Vehiculo.objects.get(patente="DEMO123")
        self.assertEqual(vehicle.cliente, client)
        self.assertTrue(client.activo)
        self.assertTrue(vehicle.activo)
        self.assertEqual((vehicle.marca, vehicle.modelo, vehicle.anio), ("Toyota", "Yaris", 2020))
        self.assertEqual(Vehiculo.objects.count(), 1)

    def test_crea_cliente_sin_usuario_si_no_hay_cuentas(self):
        call_command("seed_vehiculos", stdout=StringIO())

        client = Cliente.objects.get(documento="SEED-VEHICULO-001")
        vehicle = Vehiculo.objects.get(patente="DEMO123")
        self.assertIsNone(client.usuario_id)
        self.assertEqual(vehicle.cliente, client)
        self.assertTrue(vehicle.activo)
