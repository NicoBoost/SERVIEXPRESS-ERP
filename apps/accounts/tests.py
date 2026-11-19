import logging
import re
from contextlib import redirect_stdout
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from io import StringIO
from smtplib import SMTPAuthenticationError
from unittest.mock import patch
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.forms import RegistroClienteForm
from apps.accounts.models import RegistroCliente
from apps.accounts.rut import canonical_rut
from apps.accounts.services import email_delivery_configured, vincular_registro_cliente
from apps.customers.models import Cliente, Vehiculo


@override_settings(
    DEBUG=True,
    ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST="smtp.example.test",
    DEFAULT_FROM_EMAIL="SERVIEXPRESS <no-reply@example.test>",
    PUBLIC_BASE_URL="",
)
class RegistroClienteTests(TestCase):
    def setUp(self):
        cache.clear()

    def registration_data(self, **overrides):
        data = {
            "nombre": "  Camila ",
            "apellido": "  Soto  ",
            "rut": "12.345.678-5",
            "correo": "Camila.Soto@example.test",
            "telefono": "+56 9 1234 5678",
            "password": "TallerSeguro!2026",
            "confirmar_password": "TallerSeguro!2026",
            "consentimiento": "on",
        }
        data.update(overrides)
        return data

    def submit_registration(self, **overrides):
        return self.client.post(
            reverse("accounts:registrarse"),
            self.registration_data(**overrides),
        )

    def verification_token(self, message=None):
        email = message or mail.outbox[-1]
        match = re.search(
            r"/cuentas/verificar-correo/([A-Za-z0-9_-]+)/",
            email.body,
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def test_rut_is_normalized_and_verifier_is_checked(self):
        self.assertEqual(canonical_rut(" 12.345.678-5 "), "12345678-5")
        form = RegistroClienteForm(self.registration_data(rut="12.345.678-4"))
        self.assertFalse(form.is_valid())
        self.assertIn("rut", form.errors)

    def test_registration_creates_inactive_customer_role_and_verification_email(self):
        response = self.submit_registration()

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register_confirmation.html")
        user = get_user_model().objects.get(email="camila.soto@example.test")
        self.assertFalse(user.is_active)
        self.assertTrue(user.groups.filter(name="Cliente Web").exists())
        self.assertFalse(
            user.groups.filter(
                name__in=("Administrador", "Recepcionista", "Mecánico")
            ).exists()
        )
        self.assertEqual(len(mail.outbox), 1)
        registration = RegistroCliente.objects.get(usuario=user)
        self.assertEqual(registration.estado, RegistroCliente.Estado.PENDIENTE_CORREO)
        self.assertNotEqual(registration.token_digest, self.verification_token())

    def test_verification_email_uses_configured_application_origin(self):
        with override_settings(PUBLIC_BASE_URL="http://127.0.0.1:8000"):
            self.client.post(
                reverse("accounts:registrarse"),
                self.registration_data(),
                HTTP_HOST="localhost",
            )

        match = re.search(r"https?://[^\s]+", mail.outbox[0].body)
        self.assertIsNotNone(match)
        verification_url = urlsplit(match.group())
        self.assertEqual(verification_url.scheme, "http")
        self.assertEqual(verification_url.netloc, "127.0.0.1:8000")
        self.assertRegex(
            verification_url.path,
            r"^/cuentas/verificar-correo/[A-Za-z0-9_-]+/$",
        )

    def test_registration_without_email_verification_activates_and_allows_login(self):
        output = StringIO()
        with override_settings(
            ACCOUNT_EMAIL_VERIFICATION_REQUIRED=False,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST="",
        ):
            with redirect_stdout(output):
                response = self.submit_registration()

            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Tu cuenta está activa")
            self.assertContains(response, reverse("login"))
            self.assertEqual(output.getvalue(), "")

            user = get_user_model().objects.get(email="camila.soto@example.test")
            self.assertTrue(user.is_active)
            self.assertTrue(user.check_password("TallerSeguro!2026"))
            self.assertTrue(user.groups.filter(name="Cliente Web").exists())
            self.assertFalse(
                user.groups.filter(
                    name__in=("Administrador", "Recepcionista", "Mecánico")
                ).exists()
            )
            registration = RegistroCliente.objects.get(usuario=user)
            self.assertEqual(registration.estado, RegistroCliente.Estado.COMPLETADO)
            self.assertEqual(registration.token_digest, "")
            self.assertIsNone(registration.correo_verificado_en)
            self.assertEqual(mail.outbox, [])
            self.assertTrue(
                self.client.login(
                    username=user.email,
                    password="TallerSeguro!2026",
                )
            )
            response = self.client.get(reverse("accounts:mi_cuenta"))
            self.assertEqual(response.status_code, 200)

    def test_unverified_registration_does_not_link_existing_customer(self):
        existing = Cliente.objects.create(
            documento="12.345.678-5",
            nombre="Camila",
            apellido="Soto",
            correo="camila.soto@example.test",
            telefono="+56 9 0000 0000",
        )
        with override_settings(
            ACCOUNT_EMAIL_VERIFICATION_REQUIRED=False,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST="",
        ):
            response = self.submit_registration()

            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Cuenta creada")
            self.assertContains(response, "revisar y vincular tu ficha")
            user = get_user_model().objects.get(email="camila.soto@example.test")
            registration = RegistroCliente.objects.get(usuario=user)

            self.assertTrue(user.is_active)
            self.assertEqual(registration.estado, RegistroCliente.Estado.REVISION_PERSONAL)
            self.assertIsNone(registration.cliente_id)
            self.assertIsNone(existing.usuario_id)
            self.assertEqual(mail.outbox, [])
            login_response = self.client.post(
                reverse("login"),
                {
                    "username": user.email,
                    "password": "TallerSeguro!2026",
                },
            )
            self.assertRedirects(
                login_response,
                reverse("accounts:pendiente_revision"),
            )
            self.assertEqual(
                self.client.get(reverse("accounts:pendiente_revision")).status_code,
                200,
            )

            reviewer = get_user_model().objects.create_user(
                username="reviewer",
                email="reviewer@example.test",
                password="StaffAccess!2026",
                is_staff=True,
            )
            permission = Permission.objects.get(
                content_type__app_label="accounts",
                codename="review_registrocliente",
            )
            reviewer.user_permissions.add(permission)
            self.client.force_login(reviewer)
            review_page = self.client.get(
                reverse("accounts:revisar_registro", kwargs={"pk": registration.pk})
            )
            self.assertEqual(review_page.status_code, 200)

    def test_duplicate_email_is_generic_and_does_not_create_an_account(self):
        get_user_model().objects.create_user(
            username="existing",
            email="CAMILA.SOTO@example.test",
            password="ExistingSecure!123",
        )

        with patch("apps.accounts.services.send_mail") as send_mail_mock:
            response = self.submit_registration()
        send_mail_mock.assert_not_called()

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register_confirmation.html")
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertContains(response, "no mostramos si una ficha o correo ya existe")
        self.assertContains(response, "No se pudo completar la solicitud")
        self.assertNotContains(response, "No se pudo enviar el correo de verificación")
        self.assertEqual(mail.outbox, [])

    def test_duplicate_rut_with_different_email_is_not_created(self):
        user = get_user_model().objects.create_user(
            username="first",
            email="first@example.test",
            password="ExistingSecure!123",
            is_active=False,
        )
        RegistroCliente.objects.create(
            usuario=user,
            rut="12345678-5",
            telefono="+56 9 0000 0000",
            consentimiento_en=timezone.now(),
            consentimiento_version="2026-10",
        )

        self.submit_registration(correo="other@example.test")

        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(mail.outbox, [])

    def test_invalid_rut_and_password_mismatch_are_rejected(self):
        invalid_rut = self.submit_registration(rut="12.345.678-0")
        self.assertEqual(invalid_rut.status_code, 200)
        self.assertIn("rut", invalid_rut.context["form"].errors)

        mismatch = self.submit_registration(
            correo="different@example.test",
            confirmar_password="NotTheSame!2026",
        )
        self.assertEqual(mismatch.status_code, 200)
        self.assertIn("confirmar_password", mismatch.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_email_verification_creates_customer_and_enables_login_once(self):
        self.submit_registration()
        token = self.verification_token()
        registration = RegistroCliente.objects.get()

        response = self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )

        self.assertEqual(response.status_code, 200)
        registration.refresh_from_db()
        registration.usuario.refresh_from_db()
        self.assertEqual(registration.estado, RegistroCliente.Estado.COMPLETADO)
        self.assertTrue(registration.usuario.is_active)
        self.assertIsNotNone(registration.correo_verificado_en)
        self.assertEqual(registration.cliente.usuario, registration.usuario)
        self.assertEqual(registration.cliente.documento, "12345678-5")

        replay = self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )
        self.assertEqual(replay.status_code, 400)

    def test_verification_requires_same_origin_csrf_and_rejects_opaque_origin(self):
        self.submit_registration()
        token = self.verification_token()
        registration = RegistroCliente.objects.get()
        original_digest = registration.token_digest
        path = reverse("accounts:verificar_correo", kwargs={"token": token})
        csrf_client = Client(enforce_csrf_checks=True)

        page = csrf_client.get(path, HTTP_HOST="127.0.0.1:8000")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        csrf_token = page.cookies["csrftoken"].value

        rejected = csrf_client.post(
            path,
            HTTP_HOST="127.0.0.1:8000",
            HTTP_ORIGIN="null",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(rejected.status_code, 403)
        registration.refresh_from_db()
        registration.usuario.refresh_from_db()
        self.assertEqual(registration.token_digest, original_digest)
        self.assertFalse(registration.usuario.is_active)

        accepted = csrf_client.post(
            path,
            HTTP_HOST="127.0.0.1:8000",
            HTTP_ORIGIN="http://127.0.0.1:8000",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(accepted.status_code, 200)
        registration.refresh_from_db()
        registration.usuario.refresh_from_db()
        self.assertEqual(registration.estado, RegistroCliente.Estado.COMPLETADO)
        self.assertTrue(registration.usuario.is_active)

    def test_expired_verification_token_is_rejected(self):
        self.submit_registration()
        token = self.verification_token()
        registration = RegistroCliente.objects.get()
        registration.token_expira_en = timezone.now() - timedelta(seconds=1)
        registration.save(update_fields=("token_expira_en",))

        response = self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )

        self.assertEqual(response.status_code, 400)
        registration.refresh_from_db()
        self.assertEqual(registration.estado, RegistroCliente.Estado.PENDIENTE_CORREO)
        self.assertFalse(registration.usuario.is_active)

    def test_ambiguous_existing_customer_requires_staff_review(self):
        Cliente.objects.create(
            documento="12.345.678-5",
            nombre="Otro",
            apellido="Nombre",
            correo="camila.soto@example.test",
            telefono="+56 9 0000 0000",
        )
        self.submit_registration()
        token = self.verification_token()

        self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )

        registration = RegistroCliente.objects.get()
        registration.usuario.refresh_from_db()
        self.assertEqual(registration.estado, RegistroCliente.Estado.REVISION_PERSONAL)
        self.assertFalse(registration.usuario.is_active)
        self.assertIsNone(registration.cliente_id)

        reviewer = get_user_model().objects.create_user(
            username="reviewer",
            password="ReviewerSecure!123",
            is_staff=True,
        )
        permission = Permission.objects.get(
            content_type__app_label="accounts",
            codename="review_registrocliente",
        )
        reviewer.user_permissions.add(permission)
        self.client.force_login(reviewer)

        review_page = self.client.get(
            reverse("accounts:revisar_registro", kwargs={"pk": registration.pk})
        )
        self.assertEqual(review_page.status_code, 200)
        self.assertContains(review_page, "Otro Nombre")

        vincular_registro_cliente(
            registro_id=registration.pk,
            cliente_id=Cliente.objects.get().pk,
            usuario=reviewer,
            identidad_verificada=True,
        )
        registration.refresh_from_db()
        registration.usuario.refresh_from_db()
        self.assertEqual(registration.estado, RegistroCliente.Estado.COMPLETADO)
        self.assertTrue(registration.usuario.is_active)
        self.assertEqual(registration.revisado_por, reviewer)

    def test_unconfigured_email_does_not_verify_or_activate_account(self):
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="",
            DEFAULT_FROM_EMAIL="",
        ):
            response = self.submit_registration()

        self.assertEqual(response.status_code, 200)
        user = get_user_model().objects.get(email="camila.soto@example.test")
        registration = RegistroCliente.objects.get(usuario=user)
        self.assertFalse(user.is_active)
        self.assertEqual(registration.token_digest, "")
        self.assertIsNone(registration.correo_verificado_en)
        self.assertContains(response, "no se activará ni se considerará verificada")
        self.assertEqual(mail.outbox, [])

    def test_smtp_failure_is_logged_and_keeps_account_inactive(self):
        smtp_error = SMTPAuthenticationError(535, b"Authentication rejected")
        logger = logging.getLogger("apps.accounts.services")
        console_handler = next(
            handler
            for handler in logger.handlers
            if isinstance(handler, logging.StreamHandler)
        )
        output = StringIO()

        with patch("apps.accounts.services.send_mail", side_effect=smtp_error):
            with patch.object(console_handler, "stream", output):
                response = self.submit_registration()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No se pudo enviar el correo de verificación")
        captured_logs = output.getvalue()
        self.assertIn("Traceback (most recent call last):", captured_logs)
        self.assertIn("SMTPAuthenticationError", captured_logs)
        self.assertIn("Authentication rejected", captured_logs)
        self.assertNotIn("TallerSeguro!2026", captured_logs)
        self.assertEqual(logger.name, "apps.accounts.services")
        self.assertEqual(
            settings.LOGGING["handlers"]["accounts_console"]["class"],
            "logging.StreamHandler",
        )
        self.assertIn(
            "accounts_console",
            settings.LOGGING["loggers"]["apps.accounts.services"]["handlers"],
        )

        user = get_user_model().objects.get(email="camila.soto@example.test")
        registration = RegistroCliente.objects.get(usuario=user)
        self.assertFalse(user.is_active)
        self.assertEqual(registration.estado, RegistroCliente.Estado.PENDIENTE_CORREO)

    def test_console_backend_prints_verification_and_password_reset_links(self):
        output = StringIO()
        with override_settings(
            DEBUG=True,
            ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST="",
            DEFAULT_FROM_EMAIL="SERVIEXPRESS <no-reply@localhost>",
        ):
            with redirect_stdout(output):
                response = self.submit_registration()

            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["email_configured"])
            self.assertTrue(response.context["mail_sent"])
            user = get_user_model().objects.get(email="camila.soto@example.test")
            self.assertFalse(user.is_active)
            verification_message = BytesParser(policy=policy.default).parsebytes(
                output.getvalue().encode("utf-8")
            )
            token_match = re.search(
                r"/cuentas/verificar-correo/([A-Za-z0-9_-]+)/",
                verification_message.get_content(),
            )
            self.assertIsNotNone(token_match)
            token = token_match.group(1)

            verification = self.client.post(
                reverse("accounts:verificar_correo", kwargs={"token": token})
            )
            self.assertEqual(verification.status_code, 200)
            user.refresh_from_db()
            self.assertTrue(user.is_active)

            output.seek(0)
            output.truncate(0)
            with redirect_stdout(output):
                reset_response = self.client.post(
                    reverse("accounts:password_reset"),
                    {"email": user.email},
                )
            reset_message = BytesParser(policy=policy.default).parsebytes(
                output.getvalue().encode("utf-8")
            )
            self.assertRedirects(
                reset_response,
                reverse("accounts:password_reset_done"),
            )
            reset_match = re.search(r"http://testserver\S+", reset_message.get_content())
            self.assertIsNotNone(reset_match)

        reset_path = urlsplit(reset_match.group()).path
        response = self.client.get(reset_path)
        self.assertEqual(response.status_code, 302)
        response = self.client.get(response.url)
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            response.request["PATH_INFO"],
            {
                "new_password1": "NuevoAccesoSeguro!2026",
                "new_password2": "NuevoAccesoSeguro!2026",
            },
        )
        self.assertRedirects(response, reverse("accounts:password_reset_complete"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("NuevoAccesoSeguro!2026"))

    def test_email_delivery_configuration_is_safe_by_backend_and_environment(self):
        with override_settings(
            DEBUG=True,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        ):
            self.assertTrue(email_delivery_configured())
        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        ):
            self.assertFalse(email_delivery_configured())
        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="smtp.example.test",
            DEFAULT_FROM_EMAIL="SERVIEXPRESS <no-reply@example.test>",
        ):
            self.assertTrue(email_delivery_configured())
        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="",
            DEFAULT_FROM_EMAIL="",
        ):
            self.assertFalse(email_delivery_configured())

    def test_login_logout_and_customer_dashboard(self):
        self.submit_registration()
        token = self.verification_token()
        self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )
        registration = RegistroCliente.objects.get()
        vehicle = Vehiculo.objects.create(
            cliente=registration.cliente,
            patente="AB1234",
            marca="Toyota",
            modelo="Yaris",
            anio=2020,
        )

        login = self.client.post(
            reverse("login"),
            {
                "username": registration.usuario.username.upper(),
                "password": "TallerSeguro!2026",
            },
        )

        self.assertRedirects(login, reverse("accounts:mi_cuenta"))
        dashboard = self.client.get(reverse("accounts:mi_cuenta"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, vehicle.patente)

        logout = self.client.post(reverse("logout"))
        self.assertRedirects(logout, reverse("home"))
        self.assertRedirects(
            self.client.get(reverse("accounts:mi_cuenta")),
            f"{reverse('login')}?next={reverse('accounts:mi_cuenta')}",
        )

    def test_customer_can_add_own_vehicle_but_cannot_access_another_customers_vehicle(self):
        self.submit_registration()
        token = self.verification_token()
        self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )
        registration = RegistroCliente.objects.get()
        self.client.force_login(registration.usuario)

        created = self.client.post(
            reverse("accounts:vehiculos"),
            {
                "patente": " xy 9876 ",
                "marca": "Honda",
                "modelo": "Civic",
                "anio": "2021",
            },
        )
        self.assertRedirects(created, reverse("accounts:vehiculos"))
        self.assertTrue(
            Vehiculo.objects.filter(
                cliente=registration.cliente,
                patente="XY9876",
            ).exists()
        )

        other_client = Cliente.objects.create(
            documento="98765432-1",
            nombre="Cliente",
            apellido="Ajeno",
        )
        other_vehicle = Vehiculo.objects.create(
            cliente=other_client,
            patente="CD5678",
            marca="Honda",
            modelo="Fit",
            anio=2019,
        )
        response = self.client.get(
            reverse("accounts:editar_vehiculo", kwargs={"pk": other_vehicle.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_login_redirect_rejects_external_next_url(self):
        self.submit_registration()
        token = self.verification_token()
        self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )
        registration = RegistroCliente.objects.get()

        response = self.client.post(
            f"{reverse('login')}?next=https://attacker.example/",
            {
                "username": registration.usuario.username,
                "password": "TallerSeguro!2026",
            },
        )

        self.assertRedirects(response, reverse("accounts:mi_cuenta"))

    def test_login_is_not_available_before_email_verification(self):
        self.submit_registration()
        user = get_user_model().objects.get(email="camila.soto@example.test")

        response = self.client.post(
            reverse("login"),
            {"username": user.email, "password": "TallerSeguro!2026"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(user.is_active)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_password_reset_sends_single_use_link_and_changes_password(self):
        self.submit_registration()
        token = self.verification_token()
        self.client.post(
            reverse("accounts:verificar_correo", kwargs={"token": token})
        )
        user = get_user_model().objects.get(email="camila.soto@example.test")
        mail.outbox.clear()

        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": user.email.upper()},
        )

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        reset_url = re.search(r"http://testserver\S+", mail.outbox[0].body).group()
        reset_path = urlsplit(reset_url).path
        response = self.client.get(reset_path)
        self.assertEqual(response.status_code, 302)

        password_form_url = response.url
        response = self.client.get(password_form_url)
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            password_form_url,
            {
                "new_password1": "NuevoAccesoSeguro!2026",
                "new_password2": "NuevoAccesoSeguro!2026",
            },
        )

        self.assertRedirects(response, reverse("accounts:password_reset_complete"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("NuevoAccesoSeguro!2026"))

    def test_public_booking_offers_registration_login_and_guest_paths(self):
        response = self.client.get(reverse("public_booking:portal"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("accounts:registrarse"))
        self.assertContains(response, reverse("login"))
        self.assertContains(response, "continuar como invitado")
