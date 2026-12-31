import unittest

from catalogo.dominio.normalizacion import normalizar_producto


class TestNormalizarPiloto(unittest.TestCase):
    def test_shopify_conserva_id_aunque_no_haya_sku(self):
        tienda = {"empresa_id": 13, "plataforma": "shopify"}
        ficha = {
            "id_producto": "10",
            "nombre": "Filtro",
            "url": None,
            "variantes": [{"id_variante": "101", "sku": None}],
        }

        producto = normalizar_producto(tienda, ficha)

        self.assertEqual(producto["variantes"][0]["id_variante"], "101")
        self.assertIsNone(producto["variantes"][0]["sku"])
        self.assertIsNone(producto["oferta_producto"])

    def test_woocommerce_separa_precio_padre_y_variantes(self):
        tienda = {"empresa_id": 51, "plataforma": "woocommerce"}
        ficha = {
            "id_producto": "9994",
            "nombre": "Maza de rueda",
            "url": None,
            "tipo": "variable",
            "precio": 19900,
            "variantes_pendientes": False,
            "variantes": [
                {"id_variante": "9995", "precio": 19900},
                {"id_variante": "9996", "precio": 36900},
            ],
        }

        producto = normalizar_producto(tienda, ficha)
        precios = {v["id_variante"]: v["precio"] for v in producto["variantes"]}

        self.assertEqual(producto["oferta_producto"]["precio"], 19900)
        self.assertEqual(precios, {"9995": 19900, "9996": 36900})
        self.assertFalse(producto["variantes_pendientes"])
