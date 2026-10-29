from django.test import SimpleTestCase

from apps.staff.forms import EmpleadoForm
from apps.staff.roles import ROLE_PERMISSIONS


class RolesTests(SimpleTestCase):
    def test_se_definen_los_cuatro_roles_aprobados(self):
        self.assertEqual(
            set(ROLE_PERMISSIONS),
            {"Administrador", "Recepcionista", "Mecánico", "Cliente Web"},
        )

    def test_cliente_web_no_recibe_permisos_de_mantenedores(self):
        self.assertEqual(ROLE_PERMISSIONS["Cliente Web"], ())

    def test_roles_no_reciben_permisos_de_borrado(self):
        for permissions in ROLE_PERMISSIONS.values():
            self.assertFalse(any(".delete_" in permission for permission in permissions))

    def test_formulario_de_empleado_no_asigna_cuentas(self):
        self.assertNotIn("usuario", EmpleadoForm().fields)
