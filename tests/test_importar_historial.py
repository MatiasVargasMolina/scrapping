import sqlite3
import unittest
from contextlib import closing

from catalogo.infraestructura.bd.importar_historial import importar_historial


class TestImportarHistorial(unittest.TestCase):
    def test_reimportar_no_duplica_y_otra_captura_si_agrega(self):
        captura = {
            "id_captura": "captura-1",
            "inicio_utc": "2026-12-11T22:00:00+00:00",
            "productos": [{
                "empresa_id": 51,
                "id_producto": "9994",
                "oferta_producto": None,
                "variantes_pendientes": False,
                "variantes": [{
                    "id_variante": "9996",
                    "precio": 36900,
                    "moneda": "CLP",
                    "disponible": True,
                }],
            }],
        }
        nueva = {
            **captura,
            "id_captura": "captura-2",
            "inicio_utc": "2026-12-12T22:00:00+00:00",
        }

        with closing(sqlite3.connect(":memory:")) as conexion:
            self.assertEqual(importar_historial(conexion, captura), (1, 1))
            self.assertEqual(importar_historial(conexion, captura), (0, 1))
            self.assertEqual(importar_historial(conexion, nueva), (1, 1))

            total = conexion.execute(
                "SELECT COUNT(*) FROM observaciones_precio"
            ).fetchone()[0]
            self.assertEqual(total, 2)
