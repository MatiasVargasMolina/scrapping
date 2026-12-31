import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catalogo.infraestructura.bd import conectar
from catalogo.infraestructura.bd.plantillas import (
    consultar_resultado,
    guardar_plantilla,
    guardar_resultado,
    listar_plantillas,
)

ARBOL = {"etiqueta": "div", "hijos": [{"etiqueta": "span"}]}
REGLAS = {"nombre": ".título", "sku": ".codigo", "precio": ".precio"}
PRODUCTOS = [{"sku": "A1", "nombre": "Bujía", "precio": 2300}]
METRICAS = {"afinidad": 0.91, "detalle": {"etiquetas": 1.0}}


class TestPlantillas(unittest.TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        ruta = Path(carpeta.name) / "catalogo.sqlite3"
        entorno = patch.dict(os.environ, CATALOGO_DB=str(ruta))
        entorno.start()
        self.addCleanup(entorno.stop)

    def test_listado_ordenado_y_duplicado_no_reemplaza(self):
        self.assertEqual(listar_plantillas(), [])
        guardar_plantilla("z", ARBOL, REGLAS)
        guardar_plantilla("a", ARBOL, REGLAS)
        with self.assertRaises(ValueError):
            guardar_plantilla("a", {"etiqueta": "p"}, {})
        self.assertEqual(
            listar_plantillas(),
            [{"nombre": n, "arbol": ARBOL, "reglas": REGLAS} for n in ("a", "z")],
        )

    def test_resultado_recuperable_sin_afectar_historial(self):
        guardar_plantilla("catálogo", ARBOL, REGLAS)
        clave = guardar_resultado("catálogo", 11, PRODUCTOS, METRICAS)
        fila = consultar_resultado(clave)
        self.assertTrue(fila.pop("fecha").endswith("Z"))
        self.assertEqual(
            fila,
            {
                "id": clave,
                "plantilla": "catálogo",
                "empresa_id": 11,
                "productos": PRODUCTOS,
                "metricas": METRICAS,
            },
        )
        self.assertIsNone(consultar_resultado(clave + 1))
        with conectar(solo_lectura=True) as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM capturas").fetchone(), (0,)
            )
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM observaciones_precio").fetchone(), (0,)
            )

    def test_rechaza_resultados_sin_plantilla_o_sin_productos(self):
        with self.assertRaises(ValueError):
            guardar_resultado("ausente", 1, PRODUCTOS, METRICAS)
        guardar_plantilla("prueba", ARBOL, REGLAS)
        with self.assertRaises(ValueError):
            guardar_resultado("prueba", 1, [], METRICAS)
        self.assertIsNone(consultar_resultado(1))
