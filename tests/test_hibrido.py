"""Ejercita el contrato de revisión con HTML sintético y SQLite temporal."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from catalogo.api import app

HTML = (Path(__file__).resolve().parents[1] / "ejemplos/dom/nueva.html").read_text(
    encoding="utf-8"
)
DOS_PRECIOS = HTML.replace(
    '<b class="precio">', '<s class="anterior">$29.990</s><b class="precio">'
)


class HibridoTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.bd = Path(temporal.name) / "demo.sqlite3"
        entorno = patch.dict(os.environ, CATALOGO_DB=str(self.bd))
        entorno.start()
        self.addCleanup(entorno.stop)
        self.api = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.api.aclose)

    async def analizar(self, html=HTML, **datos):
        r = await self.api.post(
            "/dom/hibrido", json={"empresa_id": 31, "html": html, **datos}
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    async def test_regla_nueva_y_reutilizacion(self):
        primera = await self.analizar()
        self.assertEqual(primera["origen"], "propuesta")
        self.assertEqual(primera["reglas"]["precio"], ".precio")
        segunda = await self.analizar(HTML.replace("$12.900", "$15.900"))
        self.assertEqual(segunda["origen"], "plantilla")
        self.assertEqual(segunda["plantilla"], primera["plantilla"])
        self.assertEqual(segunda["productos"][0]["precio"], 15900)
        self.assertEqual(len((await self.api.get("/dom/plantillas")).json()), 1)
        self.assertNotEqual(primera["id_resultado"], segunda["id_resultado"])

    async def test_correccion_aprobacion_y_alcance_de_la_decision(self):
        propuesta = await self.analizar(DOS_PRECIOS)
        self.assertEqual(propuesta["estado"], "revision")
        self.assertEqual(propuesta["url_revision"], "/revision?id=1")
        self.assertEqual(propuesta["confianza"], "revision")
        self.assertEqual(propuesta["productos"][0]["precio"], 12900)
        self.assertNotIn(b"Pastillas de freno", self.bd.read_bytes())
        self.assertEqual((await self.api.get("/dom/plantillas")).json(), [])
        base = "/dom/revisiones/1/"
        datos = {"html": DOS_PRECIOS, "reglas": dict(propuesta["reglas"], precio="b")}
        muestra = await self.api.post(base + "validar", json=datos)
        self.assertEqual(muestra.json()["productos"], propuesta["productos"])
        self.assertEqual((await self.api.get("/dom/resultados/1")).status_code, 404)
        datos["nombre"] = "frenos"
        aprobada = await self.api.post(base + "aprobar", json=datos)
        self.assertEqual(aprobada.json()["estado"], "aprobada")
        guardada = (await self.api.get("/dom/resultados/1")).json()
        self.assertEqual(guardada["productos"], propuesta["productos"])
        self.assertEqual(guardada["empresa_id"], 31)
        self.assertEqual(
            (await self.api.post(base + "aprobar", json=datos)).status_code, 422
        )
        self.assertEqual((await self.api.post(base + "descartar")).status_code, 422)
        self.assertEqual((await self.api.get("/dom/resultados/2")).status_code, 404)

        actualizada = await self.analizar(DOS_PRECIOS.replace("$12.900", "$13.900"))
        self.assertTrue(actualizada["decision_humana_previa"])
        self.assertEqual(actualizada["productos"][0]["precio"], 13900)
        otra = await self.analizar(DOS_PRECIOS, empresa_id=32)
        self.assertEqual(otra["estado"], "revision")
        cambio = await self.analizar(DOS_PRECIOS.replace("anterior", "old"))
        self.assertEqual(cambio["estado"], "revision")

    async def test_validacion_fallida_no_finaliza_y_descartar_si(self):
        caso = await self.analizar(modo="revisar")
        self.assertEqual(caso["estado"], "revision")
        base = "/dom/revisiones/1/"
        datos = {"html": HTML, "reglas": dict(caso["reglas"], precio=".falso")}
        self.assertEqual(
            (await self.api.post(base + "validar", json=datos)).status_code, 422
        )
        datos["nombre"] = "prueba"
        self.assertEqual(
            (await self.api.post(base + "aprobar", json=datos)).status_code, 422
        )
        datos.update(html=HTML + " ", reglas=caso["reglas"])
        self.assertEqual(
            (await self.api.post(base + "aprobar", json=datos)).status_code, 422
        )
        retomada = await self.api.post(base + "retomar", json={"html": HTML})
        self.assertEqual(retomada.json()["id_revision"], 1)
        self.assertEqual(
            (await self.api.post(base + "descartar")).json()["estado"], "descartada"
        )
        datos["html"] = HTML
        self.assertEqual(
            (await self.api.post(base + "aprobar", json=datos)).status_code, 422
        )
        self.assertEqual((await self.api.get("/dom/plantillas")).json(), [])
        self.assertEqual((await self.api.get("/dom/resultados/1")).status_code, 404)

    async def test_ninguna_tarjeta_no_crea_plantilla(self):
        r = await self.analizar("<h2>Sin disponibilidad</h2>")
        self.assertEqual(r["estado"], "revision")
        self.assertEqual(r["productos"], [])
        self.assertEqual((await self.api.get("/dom/plantillas")).json(), [])

    async def test_plantillas_ambiguas_requieren_decision_aunque_los_campos_sean_claros(
        self,
    ):
        reglas = {
            "tarjeta": ".producto",
            "sku": ".sku",
            "nombre": "h2",
            "precio": ".precio",
        }
        for nombre in ["a", "b"]:
            r = await self.api.post(
                "/dom/plantillas",
                json={"html": HTML, "nombre": nombre, "reglas": reglas},
            )
            self.assertEqual(r.status_code, 201)
        respuesta = await self.analizar()
        self.assertEqual(respuesta["estado"], "revision")
        otra = (
            await self.api.post("/dom/revisiones/1/retomar", json={"html": HTML})
        ).json()
        self.assertEqual(otra["motivos"], respuesta["motivos"])
        self.assertEqual(otra["confianza"], "revision")
        await self.api.post(
            "/dom/revisiones/1/aprobar",
            json={"html": HTML, "reglas": reglas, "nombre": "a"},
        )
        self.assertEqual((await self.analizar())["plantilla"], "a")

    async def test_interfaz_y_limites(self):
        pagina = await self.api.get("/revision")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("Validar selectores", pagina.text)
        for datos in [
            {"modo": "otro"},
            {"empresa_id": -1},
            {"guardar": False},
            {"pesos": [0, 0, 0, 0]},
        ]:
            r = await self.api.post(
                "/dom/hibrido", json={"html": HTML, "empresa_id": 31, **datos}
            )
            self.assertEqual(r.status_code, 422)
