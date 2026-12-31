"""Flujo HTTP contra una base temporal, con transporte ASGI en memoria."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from catalogo.api import app

EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos" / "dom"
BASE = (EJEMPLOS / "referencia.html").read_text(encoding="utf-8")
NUEVA = (EJEMPLOS / "nueva.html").read_text(encoding="utf-8")
REGLAS = {"tarjeta": ".producto", "sku": ".sku", "nombre": "h2", "precio": ".precio"}


class TestApiDom(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.bd = Path(carpeta.name) / "dom.sqlite3"
        entorno = patch.dict(os.environ, CATALOGO_DB=str(self.bd))
        entorno.start()
        self.addCleanup(entorno.stop)
        self.cliente = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://prueba"
        )
        self.addAsyncCleanup(self.cliente.aclose)

    async def registrar(self, nombre="tienda", html=BASE, reglas=REGLAS):
        respuesta = await self.cliente.post(
            "/dom/plantillas", json={"nombre": nombre, "html": html, "reglas": reglas}
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        self.assertEqual(respuesta.json()["productos_validados"], 2)

    async def extraer(self, **kwargs):
        respuesta = await self.cliente.post(
            "/dom/extraer", json={"html": NUEVA, "empresa_id": 31, **kwargs}
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return respuesta.json()

    async def test_comparacion_sin_persistir(self):
        respuesta = await self.cliente.post(
            "/dom/comparar", json={"html_a": BASE, "html_b": NUEVA}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertAlmostEqual(respuesta.json()["afinidad"], 0.86655844)
        self.assertFalse(self.bd.exists())

    async def test_no_compara_urls_ni_paginas_vacias(self):
        for vacio in ["https://example.org", "<body><script>render()</script></body>"]:
            respuesta = await self.cliente.post(
                "/dom/comparar", json={"html_a": BASE, "html_b": vacio}
            )
            self.assertEqual(respuesta.status_code, 422)

    async def test_registro_extraccion_y_lectura(self):
        await self.registrar()
        listado = (await self.cliente.get("/dom/plantillas")).json()
        self.assertEqual(listado, [{"nombre": "tienda", "reglas": REGLAS}])
        respuesta = await self.extraer()
        self.assertEqual(respuesta["estado"], "extraido")
        self.assertEqual(respuesta["plantilla"], "tienda")
        self.assertEqual(
            respuesta["productos"][0],
            {
                "sku": "PF-22",
                "nombre": "Pastillas de freno",
                "moneda": "CLP",
                "precio": 12900,
            },
        )
        self.assertEqual(len(respuesta["productos"]), 2)
        consulta = await self.cliente.get(
            f"/dom/resultados/{respuesta['id_resultado']}"
        )
        self.assertEqual(consulta.json()["productos"], respuesta["productos"])
        self.assertEqual(consulta.json()["empresa_id"], 31)
        self.assertNotIn(b"<article", self.bd.read_bytes())

    async def test_no_guarda_sin_plantilla_o_bajo_umbral(self):
        self.assertEqual((await self.extraer())["motivo"], "sin_plantillas")
        await self.registrar()
        self.assertEqual(
            (await self.extraer(umbral=0.90))["motivo"], "afinidad_insuficiente"
        )
        simulacion = await self.extraer(guardar=False)
        self.assertIsNone(simulacion["id_resultado"])
        self.assertEqual(len(simulacion["productos"]), 2)
        self.assertEqual((await self.cliente.get("/dom/resultados/1")).status_code, 404)

    async def test_incluso_con_afinidad_perfecta_rechaza_precio_invalido(self):
        await self.registrar()
        respuesta = await self.extraer(html=BASE.replace("$9.500", "Consultar"))
        self.assertEqual(respuesta["candidatas"][0]["afinidad"], 1)
        self.assertEqual(respuesta["motivo"], "extraccion_invalida")
        self.assertEqual(respuesta["productos"], [])
        self.assertEqual((await self.cliente.get("/dom/resultados/1")).status_code, 404)

    async def test_margen_evitar_ambiguedad(self):
        await self.registrar()
        await self.registrar("otra", NUEVA)
        ambiguo = await self.extraer(margen=0.15)
        self.assertEqual(ambiguo["motivo"], "plantillas_ambiguas")
        self.assertIsNone(ambiguo["id_resultado"])
        self.assertEqual((await self.extraer(margen=0.05))["plantilla"], "otra")

    async def test_empate_solo_un_selector_funciona(self):
        await self.registrar()
        await self.registrar(
            "distinta",
            BASE.replace('class="sku"', 'class="codigo"'),
            dict(REGLAS, sku=".codigo"),
        )
        respuesta = await self.extraer(margen=0)
        self.assertEqual(respuesta["plantilla"], "tienda")
        self.assertFalse(respuesta["candidatas"][0]["valida"])

    async def test_rechaza_reglas_y_parametros_invalidos(self):
        error = await self.cliente.post(
            "/dom/plantillas",
            json={
                "nombre": "mal",
                "html": BASE,
                "reglas": dict(REGLAS, precio=".inexistente"),
            },
        )
        self.assertEqual(error.status_code, 422)
        self.assertEqual((await self.cliente.get("/dom/plantillas")).json(), [])
        for opciones in [
            {"pesos": [0, 0, 0, 0]},
            {"pesos": [1, -1, 1, 1]},
            {"margen": 1.1},
            {"umbral": -1},
            {"empresa_id": 0},
            {"url": "https://example.org"},
        ]:
            with self.subTest(opciones=opciones):
                error = await self.cliente.post(
                    "/dom/extraer", json={"html": BASE, "empresa_id": 4, **opciones}
                )
                self.assertEqual(error.status_code, 422)
                self.assertNotIn("Filtro de aceite", error.text)
