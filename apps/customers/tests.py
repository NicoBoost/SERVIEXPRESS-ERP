from django.test import SimpleTestCase

from apps.core.text import normalizar_codigo
from apps.customers.forms import ClienteForm


class NormalizacionClienteTests(SimpleTestCase):
    def test_documento_se_recorta_y_normaliza(self):
        self.assertEqual(normalizar_codigo("  12.345-k  "), "12.345-K")

    def test_formulario_no_permite_vincular_cuentas_de_usuario(self):
        self.assertNotIn("usuario", ClienteForm().fields)
