from django.test import SimpleTestCase
from django.urls import reverse, resolve
from apps.core.views import home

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
