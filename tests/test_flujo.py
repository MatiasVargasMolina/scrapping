"""Ejercita la interfaz de consola y el circuito de actualización sin tráfico externo."""

import csv
import json
import os
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catalogo.aplicacion import (
    diagnosticar_fuentes,
    exportar_excel,
    extraer_automatico,
    normalizar_automatico,
)
from catalogo.cli import main
from catalogo.infraestructura.bd import conectar, importar_automatico
from catalogo.infraestructura.tiendas import paginar_woocommerce


class TestFlujo(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        raiz = Path(stack.enter_context(TemporaryDirectory()))
        self.salidas = raiz / "salidas"
        empresas = raiz / "empresas.json"
        empresas.write_text(
            json.dumps(
                {
                    "empresas": [
                        {
                            "id": 91,
                            "nombre": "Tienda",
                            "url": "https://tienda.example/",
                            "clasificacion": "Compra web y precios",
                            "precio_publico": "Sí",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        stack.enter_context(
            patch.dict(os.environ, CATALOGO_DB=str(raiz / "base.sqlite3"))
        )
        for modulo in (
            diagnosticar_fuentes,
            extraer_automatico,
            normalizar_automatico,
            importar_automatico,
            exportar_excel,
        ):
            stack.enter_context(patch.object(modulo, "SALIDAS", self.salidas))
        for modulo in (diagnosticar_fuentes, exportar_excel):
            stack.enter_context(patch.object(modulo, "EMPRESAS", empresas))
        stack.enter_context(patch("builtins.print"))
        stack.enter_context(
            patch("socket.getaddrinfo", side_effect=AssertionError("Conexión real"))
        )

    def test_diagnostico_actualizacion_e_historial(self):
        html = b'<script src="/wp-content/plugins/woocommerce/app.js"></script>'
        with (
            patch.object(diagnosticar_fuentes, "permite_lectura", return_value=True),
            patch.object(diagnosticar_fuentes, "descargar", return_value=html),
        ):
            main(["diagnosticar_fuentes", "--limite", "1"])

        def respuesta(precio):
            return (
                [
                    {
                        "id": 123,
                        "name": "Filtro",
                        "type": "simple",
                        "prices": {
                            "price": precio,
                            "currency_minor_unit": 0,
                            "currency_code": "CLP",
                        },
                    }
                ],
                1,
            )

        with (
            patch.object(extraer_automatico, "comprobar_permiso") as permiso,
            patch.object(
                paginar_woocommerce,
                "leer_productos",
                side_effect=[respuesta("1000"), respuesta("1200")],
            ),
        ):
            main(["extraer_automatico", "--solo", "91"])
            main(["normalizar_automatico"])
            main(["importar_automatico"])
            main(["actualizar_catalogo"])
            self.assertEqual(permiso.call_count, 2)

        main(["importar_automatico"])
        with conectar(solo_lectura=True) as db:
            self.assertEqual(
                db.execute(
                    "SELECT precio FROM observaciones_precio ORDER BY precio"
                ).fetchall(),
                [("1000",), ("1200",)],
            )
        main(["exportar_excel"])
        with (self.salidas / "revision_catalogo.csv").open(
            encoding="utf-8-sig", newline=""
        ) as archivo:
            filas = list(csv.DictReader(archivo, delimiter=";"))
        self.assertEqual(len(filas), 1)
        self.assertEqual((filas[0]["tienda"], filas[0]["precio"]), ("Tienda", "1200"))

    def test_no_consulta_tienda_si_robots_bloquea(self):
        with (
            patch.object(diagnosticar_fuentes, "permite_lectura", return_value=False),
            patch.object(diagnosticar_fuentes, "descargar") as descargar,
        ):
            main(["diagnosticar_fuentes"])
            descargar.assert_not_called()
        datos = json.loads(
            (self.salidas / "diagnostico_fuentes.json").read_text(encoding="utf-8")
        )
        self.assertEqual(datos["tiendas"][0]["estado"], "no_permitida_por_robots")

    def test_actualizar_sin_fichas_explica_el_prerrequisito(self):
        with self.assertRaisesRegex(SystemExit, "importar_automatico"):
            main(["actualizar_catalogo"])
