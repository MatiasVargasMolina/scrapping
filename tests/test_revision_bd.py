import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from catalogo.infraestructura.bd import conectar
from catalogo.infraestructura.bd.plantillas import (
    consultar_resultado,
    consultar_revision,
    crear_revision,
    descartar_revision,
    guardar_extraccion,
    guardar_plantilla,
    listar_plantillas,
)

ARBOL = {"etiqueta": "div", "hijos": [{"etiqueta": "span"}]}
REGLAS = {"nombre": ".título", "sku": ".codigo", "precio": ".precio"}
PRODUCTOS = [{"sku": "A1", "nombre": "Bujía", "precio": 2300}]


class TestRevisionBD(unittest.TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        ruta = Path(carpeta.name) / "catalogo.sqlite3"
        entorno = patch.dict(os.environ, CATALOGO_DB=str(ruta))
        entorno.start()
        self.addCleanup(entorno.stop)

    def test_descartar_revision_es_definitivo(self):
        self.assertIsNone(consultar_revision(1))
        clave = crear_revision(17, "abc")
        self.assertEqual(
            consultar_revision(clave),
            {"id": clave, "empresa_id": 17, "huella": "abc", "estado": "pendiente"},
        )
        descartar_revision(clave)
        with self.assertRaises(ValueError):
            descartar_revision(clave)
        with self.assertRaises(ValueError):
            guardar_extraccion("p", ARBOL, REGLAS, 17, PRODUCTOS, {}, clave)
        self.assertEqual(consultar_revision(clave)["estado"], "descartada")
        self.assertEqual(listar_plantillas(), [])
        self.assertIsNone(consultar_resultado(1))

    def test_empresa_erronea_o_fallo_al_guardar_revierte_aprobacion_y_plantilla(self):
        clave = crear_revision(17, "xyz")
        for empresa, productos in [(18, PRODUCTOS), (17, [])]:
            with self.subTest(empresa=empresa):
                with self.assertRaises(ValueError):
                    guardar_extraccion(
                        "p", ARBOL, REGLAS, empresa, productos, {}, clave
                    )
                self.assertEqual(consultar_revision(clave)["estado"], "pendiente")
                self.assertEqual(listar_plantillas(), [])
                self.assertIsNone(consultar_resultado(1))
        resultado = guardar_extraccion("p", ARBOL, REGLAS, 17, PRODUCTOS, {}, clave)
        self.assertEqual(consultar_resultado(resultado)["productos"], PRODUCTOS)
        self.assertEqual(consultar_revision(clave)["estado"], "aprobada")
        with self.assertRaises(ValueError):
            descartar_revision(clave)

    def test_reutiliza_solo_plantillas_identicas(self):
        guardar_plantilla("p", ARBOL, REGLAS)
        reglas = dict(reversed(REGLAS.items()))
        guardar_extraccion("p", ARBOL, reglas, 17, PRODUCTOS, {})
        self.assertEqual(len(listar_plantillas()), 1)
        for arbol, selectores in [({}, REGLAS), (ARBOL, {"sku": "span"})]:
            with self.assertRaises(ValueError):
                guardar_extraccion("p", arbol, selectores, 17, PRODUCTOS, {})
        self.assertIsNone(consultar_resultado(2))

    def test_dos_aprobaciones_concurrentes_guardan_un_solo_resultado(self):
        clave = crear_revision(17, "abc")
        inicio = Barrier(2)

        def aprobar(nombre):
            inicio.wait(timeout=5)
            try:
                return guardar_extraccion(
                    nombre, ARBOL, REGLAS, 17, PRODUCTOS, {}, clave
                )
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = list(pool.map(aprobar, ["p1", "p2"]))
        self.assertCountEqual(ids, [1, None])
        self.assertEqual(consultar_revision(clave)["estado"], "aprobada")
        self.assertEqual(len(listar_plantillas()), 1)
        with conectar(solo_lectura=True) as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM resultados_dom").fetchone(), (1,)
            )
