from decimal import Decimal
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.inventory.models import Repuesto
from apps.purchasing.models import (
    DetalleOrdenCompra,
    DetalleRecepcion,
    OrdenCompra,
    RecepcionMercaderia,
)
from apps.purchasing.services import (
    cambiar_estado_compra,
    crear_orden_compra,
    registrar_recepcion,
)
from apps.suppliers.models import Proveedor

User = get_user_model()


class OrdenCompraTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="compras-test")
        self.usuario.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="purchasing",
                codename="add_ordencompra",
            ),
            Permission.objects.get(
                content_type__app_label="purchasing",
                codename="manage_all_ordencompra",
            ),
            Permission.objects.get(
                content_type__app_label="purchasing",
                codename="receive_goods",
            ),
        )
        self.proveedor = Proveedor.objects.create(
            documento="PROV-001", razon_social="Proveedor de prueba"
        )
        self.repuesto = Repuesto.objects.create(
            sku="REP-PO-1",
            nombre="Bujía",
            precio_referencia=Decimal("3000.00"),
            stock_actual=3,
        )

    def test_total_calculado_y_crear_orden_no_modifica_stock(self):
        orden = crear_orden_compra(
            proveedor=self.proveedor,
            usuario=self.usuario,
            observaciones="Prueba",
        )
        DetalleOrdenCompra.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=4,
            precio_unitario=Decimal("2750.00"),
        )
        self.assertEqual(orden.total, Decimal("11000.00"))
        self.repuesto.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 3)

    def test_no_se_envia_orden_vacia(self):
        orden = crear_orden_compra(
            proveedor=self.proveedor,
            usuario=self.usuario,
        )
        with self.assertRaises(ValidationError):
            cambiar_estado_compra(
                orden_id=orden.pk,
                nuevo_estado=OrdenCompra.Estado.ENVIADA,
                usuario=self.usuario,
            )

    def test_envio_y_cancelacion_de_orden(self):
        orden = crear_orden_compra(proveedor=self.proveedor, usuario=self.usuario)
        DetalleOrdenCompra.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=1,
            precio_unitario=Decimal("3000.00"),
        )
        cambiar_estado_compra(
            orden_id=orden.pk,
            nuevo_estado=OrdenCompra.Estado.ENVIADA,
            usuario=self.usuario,
        )
        orden.refresh_from_db()
        self.assertEqual(orden.estado, OrdenCompra.Estado.ENVIADA)
        cambiar_estado_compra(
            orden_id=orden.pk,
            nuevo_estado=OrdenCompra.Estado.CANCELADA,
            usuario=self.usuario,
        )

    def test_recepcionista_crea_orden_y_lineas_sin_sumar_stock(self):
        grupo = Group.objects.create(name="Recepcionista")
        usuario = User.objects.create_user(username="compras-web")
        usuario.groups.add(grupo)
        grupo.permissions.add(
            Permission.objects.get(
                content_type__app_label="purchasing",
                codename="add_ordencompra",
            ),
            Permission.objects.get(
                content_type__app_label="purchasing",
                codename="view_ordencompra",
            ),
        )
        self.client.force_login(usuario)
        response = self.client.post(
            reverse("purchasing:crear"),
            {
                "proveedor": self.proveedor.pk,
                "observaciones": "Solicitud de prueba",
                "lineas-TOTAL_FORMS": "1",
                "lineas-INITIAL_FORMS": "0",
                "lineas-MIN_NUM_FORMS": "0",
                "lineas-MAX_NUM_FORMS": "1000",
                "lineas-0-repuesto": self.repuesto.pk,
                "lineas-0-cantidad": "2",
                "lineas-0-precio_unitario": "2800.00",
            },
        )
        self.assertEqual(response.status_code, 302)
        orden = OrdenCompra.objects.get()
        self.assertEqual(orden.total, Decimal("5600.00"))
        self.repuesto.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 3)

    def test_gestionar_estado_pasa_orden_al_formulario(self):
        orden = crear_orden_compra(
            proveedor=self.proveedor,
            usuario=self.usuario,
        )
        DetalleOrdenCompra.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=1,
            precio_unitario=Decimal("3000.00"),
        )
        self.client.force_login(self.usuario)

        response = self.client.post(
            reverse("purchasing:estado", args=(orden.pk,)),
            {"estado": OrdenCompra.Estado.ENVIADA},
        )

        self.assertRedirects(
            response,
            reverse("purchasing:detalle", args=(orden.pk,)),
        )
        orden.refresh_from_db()
        self.assertEqual(orden.estado, OrdenCompra.Estado.ENVIADA)

    def crear_orden_enviada(self, cantidad=5):
        orden = crear_orden_compra(
            proveedor=self.proveedor,
            usuario=self.usuario,
        )
        detalle = DetalleOrdenCompra.objects.create(
            orden=orden,
            repuesto=self.repuesto,
            cantidad=cantidad,
            precio_unitario=Decimal("3000.00"),
        )
        cambiar_estado_compra(
            orden_id=orden.pk,
            nuevo_estado=OrdenCompra.Estado.ENVIADA,
            usuario=self.usuario,
        )
        return orden, detalle

    def registrar(self, orden, detalle, cantidad, danada=0, solicitud_id=None):
        return registrar_recepcion(
            orden_id=orden.pk,
            usuario=self.usuario,
            solicitud_id=solicitud_id or uuid.uuid4(),
            numero_documento=f"GUIA-{uuid.uuid4().hex[:12]}",
            observaciones="Recepción de prueba",
            lineas=[
                {
                    "detalle_orden_id": detalle.pk,
                    "cantidad_recibida": cantidad,
                    "cantidad_danada": danada,
                    "observaciones": "Daño de embalaje" if danada else "",
                }
            ],
        )

    def test_recepcion_parcial_registra_solo_unidades_aceptadas(self):
        orden, detalle = self.crear_orden_enviada()
        recepcion, creada = self.registrar(orden, detalle, 2, danada=1)
        self.assertTrue(creada)
        self.assertEqual(
            DetalleRecepcion.objects.get(recepcion=recepcion).cantidad_aceptada,
            1,
        )
        self.repuesto.refresh_from_db()
        orden.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 4)
        self.assertEqual(orden.estado, OrdenCompra.Estado.PARCIALMENTE_RECIBIDA)

    def test_recepcion_total_actualiza_estado_y_no_duplica_por_reenvio(self):
        orden, detalle = self.crear_orden_enviada(cantidad=3)
        token = uuid.uuid4()
        recepcion, creada = self.registrar(
            orden, detalle, 3, solicitud_id=token
        )
        repetida, creada_otra_vez = self.registrar(
            orden, detalle, 3, solicitud_id=token
        )
        self.assertTrue(creada)
        self.assertFalse(creada_otra_vez)
        self.assertEqual(recepcion.pk, repetida.pk)
        self.repuesto.refresh_from_db()
        orden.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 6)
        self.assertEqual(orden.estado, OrdenCompra.Estado.RECIBIDA)
        self.assertEqual(recepcion.detalles.first().movimiento_inventario.delta, 3)

    def test_rechaza_exceso_y_cantidades_danadas_invalidas_sin_cambios(self):
        orden, detalle = self.crear_orden_enviada(cantidad=2)
        with self.assertRaises(ValidationError):
            self.registrar(orden, detalle, 3)
        with self.assertRaises(ValidationError):
            self.registrar(orden, detalle, 1, danada=2)
        self.repuesto.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 3)
        self.assertEqual(RecepcionMercaderia.objects.count(), 0)

    def test_usuario_sin_permiso_no_puede_registrar_recepcion(self):
        orden, detalle = self.crear_orden_enviada()
        sin_permiso = User.objects.create_user(username="sin-permiso-recepcion")
        with self.assertRaises(PermissionDenied):
            registrar_recepcion(
                orden_id=orden.pk,
                usuario=sin_permiso,
                solicitud_id=uuid.uuid4(),
                numero_documento="GUIA-NO-AUTORIZADA",
                observaciones="Prueba",
                lineas=[
                    {
                        "detalle_orden_id": detalle.pk,
                        "cantidad_recibida": 1,
                        "cantidad_danada": 0,
                        "observaciones": "",
                    }
                ],
            )

    def test_pantallas_de_recepcion_permiten_consultar_y_registrar(self):
        orden, detalle = self.crear_orden_enviada(cantidad=2)
        self.client.force_login(self.usuario)
        pendientes = self.client.get(reverse("purchasing:recepciones_pendientes"))
        self.assertEqual(pendientes.status_code, 200)
        historial = self.client.get(reverse("purchasing:recepciones"))
        self.assertEqual(historial.status_code, 200)

        url = reverse("purchasing:recepcion_crear", args=(orden.pk,))
        formulario = self.client.get(url)
        self.assertEqual(formulario.status_code, 200)
        solicitud_id = formulario.context["form"]["solicitud_id"].value()
        respuesta = self.client.post(
            url,
            {
                "numero_documento": "GUIA-WEB-1",
                "observaciones": "Llegó en buen estado",
                "solicitud_id": solicitud_id,
                f"cantidad_{detalle.pk}": 2,
                f"danada_{detalle.pk}": 0,
                f"observacion_{detalle.pk}": "",
            },
        )
        self.assertEqual(respuesta.status_code, 302)
        recepcion = RecepcionMercaderia.objects.get(numero_documento="GUIA-WEB-1")
        detalle_response = self.client.get(
            reverse("purchasing:recepcion_detalle", args=(recepcion.pk,))
        )
        self.assertEqual(detalle_response.status_code, 200)
