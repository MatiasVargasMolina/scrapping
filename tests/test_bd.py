import json
import os
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catalogo.infraestructura.archivos import leer_capturas
from catalogo.infraestructura.bd import conectar, empresas_con_fichas, inicializar
from catalogo.infraestructura.bd.importar_automatico import (
    importar as importar_capturas,
)
from catalogo.infraestructura.bd.importar_sqlite import importar as importar_productos

PRODUCTO = {
    "empresa_id": 3,
    "id_producto": "abc-123",
    "nombre": "Bujía",
    "plataforma": "woocommerce",
    "url": None,
    "oferta_producto": {"precio": 500, "moneda": "CLP"},
    "variantes_pendientes": False,
    "variantes": [],
}
CAPTURA = {
    "id_captura": "c1",
    "inicio_utc": "2026-01-01T00:00:00Z",
    "productos": [PRODUCTO],
}


class TestBaseDeDatos(unittest.TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "catálogo #1" / "prueba.sqlite3"
        entorno = patch.dict(os.environ, CATALOGO_DB=str(self.ruta))
        entorno.start()
        self.addCleanup(entorno.stop)

    def test_lectura_no_crea_ni_modifica_y_conexion_se_cierra(self):
        self.assertEqual(empresas_con_fichas(), [])
        with self.assertRaises(sqlite3.OperationalError), conectar(solo_lectura=True):
            self.fail("Se abrió una base inexistente")
        self.assertFalse(self.ruta.parent.exists())
        with conectar() as db:
            inicializar(db)
        self.assertTrue(self.ruta.is_file())
        with conectar(solo_lectura=True) as lectura:
            with self.assertRaises(sqlite3.OperationalError):
                lectura.execute("DELETE FROM capturas")
        with self.assertRaises(sqlite3.ProgrammingError):
            lectura.execute("SELECT 1")

    def test_avances_de_varias_tiendas_se_importan_una_vez(self):
        carpeta = self.ruta.parent
        carpeta.mkdir()
        for nombre, id_tienda in (
            ("capturas_automaticas.json", 3),
            ("avance_woo_7.json", 7),
            ("avance_woo_88.json", 88),
        ):
            producto = dict(PRODUCTO, empresa_id=id_tienda)
            captura = dict(CAPTURA, id_captura=f"c{id_tienda}", productos=[producto])
            (carpeta / nombre).write_text(json.dumps({"capturas": [captura]}), encoding="utf-8")
        capturas = leer_capturas(carpeta)
        with conectar() as db:
            self.assertEqual(importar_capturas(db, capturas), (3, 3))
            self.assertEqual(importar_capturas(db, capturas), (0, 0))
        self.assertEqual(empresas_con_fichas(), [3, 7, 88])

    def test_amplia_esquema_anterior_sin_perder_historial(self):
        with conectar() as db:
            db.execute("CREATE TABLE capturas (id_captura TEXT PRIMARY KEY, inicio_utc TEXT)")
            db.execute("INSERT INTO capturas VALUES ('previa', '2026-01-01T00:00:00Z')")
        self.assertEqual(empresas_con_fichas(), [])
        with conectar() as db:
            self.assertEqual(importar_capturas(db, [CAPTURA]), (1, 1))
            self.assertEqual(importar_capturas(db, [CAPTURA]), (0, 0))
            self.assertEqual(importar_productos(db, [PRODUCTO]), (1, 0))
            self.assertEqual(importar_productos(db, [PRODUCTO]), (1, 0))
        with conectar(solo_lectura=True) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM capturas").fetchone(), (2,))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(empresas_con_fichas(), [3])

    def test_error_en_otra_captura_revierte_el_lote_completo(self):
        rota = dict(CAPTURA, id_captura="c2", productos=[dict(PRODUCTO, plataforma=None)])
        with conectar() as db:
            with self.assertRaises(sqlite3.IntegrityError):
                importar_capturas(db, [CAPTURA, rota])
            for tabla in ("capturas", "fichas_captura", "observaciones_precio"):
                with self.subTest(tabla=tabla):
                    self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone(), (0,))

    def test_rechaza_fichas_sin_captura_al_reabrir(self):
        with conectar() as db:
            inicializar(db)
        with self.assertRaises(sqlite3.IntegrityError), conectar() as db:
            db.execute("INSERT INTO fichas_captura VALUES ('x', 3, 'abc', 'shopify', '{}')")
