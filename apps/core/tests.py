from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import SimpleTestCase, TestCase
from django.urls import resolve, reverse

from apps.core.views import home
from apps.inventory.models import Repuesto


class HomeSmokeTest(SimpleTestCase):
    def test_homepage_returns_success(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SERVIEXPRESS")

    def test_home_url_resolves_to_home_view(self):
        self.assertEqual(resolve("/").func, home)

    def test_mantenedores_requieren_autenticacion(self):
        response = self.client.get(reverse("customers:clientes:listar"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('customers:clientes:listar')}",
        )

    def test_ajuste_de_stock_requiere_autenticacion(self):
        response = self.client.get(reverse("inventory:ajustar_stock"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('inventory:ajustar_stock')}",
        )


class HomeLowStockAlertTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="inventory-viewer")
        permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(Repuesto),
            codename="view_repuesto",
        )
        self.user.user_permissions.add(permission)
        self.client.force_login(self.user)

    def test_dashboard_lists_active_parts_below_minimum_only(self):
        Repuesto.objects.create(
            sku="FILTRO-ACEITE",
            nombre="Filtro de aceite",
            precio_referencia="1000.00",
            stock_actual=0,
            stock_minimo=1,
        )
        Repuesto.objects.create(
            sku="BUJIA-OK",
            nombre="Bujía con stock",
            precio_referencia="1000.00",
            stock_actual=4,
            stock_minimo=3,
        )
        Repuesto.objects.create(
            sku="PASTILLA-EQ",
            nombre="Pastilla al mínimo",
            precio_referencia="1000.00",
            stock_actual=2,
            stock_minimo=2,
        )
        Repuesto.objects.create(
            sku="REPUESTO-INACTIVO",
            nombre="Repuesto inactivo",
            precio_referencia="1000.00",
            stock_actual=0,
            stock_minimo=5,
            activo=False,
        )

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Stock bajo")
        self.assertContains(response, "Filtro de aceite")
        self.assertNotContains(response, "Pastilla al mínimo")
        self.assertNotContains(response, "Bujía con stock")
        self.assertNotContains(response, "Repuesto inactivo")
        self.assertContains(response, "js/stock-alert.js")

    def test_dashboard_does_not_show_stock_to_users_without_permission(self):
        self.user.user_permissions.clear()
        Repuesto.objects.create(
            sku="FILTRO-PRIVADO",
            nombre="Repuesto restringido",
            precio_referencia="1000.00",
            stock_actual=0,
            stock_minimo=1,
        )

        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "Stock bajo")
        self.assertNotContains(response, "Repuesto restringido")
