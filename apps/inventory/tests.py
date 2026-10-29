from django.core.exceptions import ValidationError
from django.test import TestCase
from unittest.mock import patch

from apps.inventory.models import MovimientoInventario, Repuesto
from apps.inventory.services import ajustar_stock, validar_ajuste


class ValidacionAjusteStockTests(TestCase):
    def test_acepta_entrada_positiva(self):
        validar_ajuste(MovimientoInventario.Tipo.ENTRADA, 4)

    def test_acepta_salida_negativa(self):
        validar_ajuste(MovimientoInventario.Tipo.SALIDA, -2)

    def test_rechaza_stock_cero_o_tipo_con_signo_incorrecto(self):
        for tipo, delta in (
            (MovimientoInventario.Tipo.ENTRADA, 0),
            (MovimientoInventario.Tipo.ENTRADA, -1),
            (MovimientoInventario.Tipo.SALIDA, 1),
            ("INVALIDO", 1),
        ):
            with self.subTest(tipo=tipo, delta=delta):
                with self.assertRaises(ValidationError):
                    validar_ajuste(tipo, delta)

    @patch("apps.inventory.services.connection")
    def test_oracle_usa_el_paquete_plsql(self, connection):
        connection.vendor = "oracle"
        ajustar_stock(
            repuesto_id=1,
            tipo="ENTRADA",
            delta=1,
            usuario_id=7,
            observacion="Recepción de prueba",
        )
        connection.cursor.return_value.__enter__.return_value.callproc.assert_called_once_with(
            "PKG_INVENTARIO.AJUSTAR_STOCK",
            [1, "ENTRADA", 1, None, 7, "", "Recepción de prueba"],
        )


class AjusteStockTests(TestCase):
    def setUp(self):
        self.repuesto = Repuesto.objects.create(
            sku="INV-TEST-1",
            nombre="Filtro",
            precio_referencia="1000.00",
            stock_actual=2,
        )

    def test_ajuste_local_actualiza_stock_y_guarda_usuario_y_motivo(self):
        ajustar_stock(
            repuesto_id=self.repuesto.pk,
            tipo=MovimientoInventario.Tipo.ENTRADA,
            delta=3,
            usuario_id=None,
            referencia="DOC-1",
            observacion="Regularización autorizada",
        )
        self.repuesto.refresh_from_db()
        movimiento = MovimientoInventario.objects.get(repuesto=self.repuesto)
        self.assertEqual(self.repuesto.stock_actual, 5)
        self.assertEqual(movimiento.delta, 3)
        self.assertEqual(movimiento.observacion, "Regularización autorizada")

    def test_ajuste_no_permite_stock_negativo_ni_motivo_vacio(self):
        for kwargs in (
            {
                "tipo": MovimientoInventario.Tipo.SALIDA,
                "delta": -3,
                "observacion": "Consumo",
            },
            {
                "tipo": MovimientoInventario.Tipo.AJUSTE,
                "delta": 1,
                "observacion": "   ",
            },
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValidationError):
                    ajustar_stock(repuesto_id=self.repuesto.pk, **kwargs)
        self.repuesto.refresh_from_db()
        self.assertEqual(self.repuesto.stock_actual, 2)
