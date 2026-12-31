import unittest
from pathlib import Path

from catalogo.dominio.dom import parsear_html
from catalogo.dominio.extractor_dom import extraer_productos
from catalogo.dominio.propuestas import proponer


def tarjeta(sku, extra=""):
    return (
        '<article class="producto"><h2>Filtro</h2>'
        f'<span class="sku">{sku}</span><b class="precio">$1.250</b>{extra}</article>'
    )


class PropuestasTest(unittest.TestCase):
    def test_ejemplos_reales_del_proyecto(self):
        carpeta = Path(__file__).resolve().parents[1] / "ejemplos" / "dom"
        for nombre in ("referencia.html", "nueva.html"):
            with self.subTest(nombre=nombre):
                raiz = parsear_html((carpeta / nombre).read_text(encoding="utf-8"))
                resultado = proponer(raiz)
                self.assertEqual(resultado["confianza"], "alta")
                self.assertEqual(resultado["tarjetas"], 2)
                self.assertEqual(
                    resultado["reglas"],
                    {
                        "tarjeta": ".producto",
                        "sku": ".sku",
                        "nombre": "h2",
                        "precio": ".precio",
                    },
                )
                self.assertEqual(
                    resultado["productos"], extraer_productos(raiz, resultado["reglas"])
                )
                self.assertTrue(resultado["motivos"])

    def test_tarjetas_sin_clases(self):
        html = "".join(
            f'<li><strong itemprop="sku">{sku}</strong><h3>Balata</h3><b>CLP 990</b></li>'
            for sku in ("A1", "A2")
        )
        resultado = proponer(parsear_html(f"<ul>{html}</ul>"))
        self.assertEqual(resultado["confianza"], "alta")
        self.assertEqual(
            resultado["reglas"],
            {
                "tarjeta": "li",
                "sku": "strong",
                "nombre": "h3",
                "precio": "b",
            },
        )

    def test_precio_anterior_requiere_revision_aunque_haya_vista_previa(self):
        for extra in (
            '<i class="anterior">1490</i>',
            "<i>CLP 1490</i>",
            "<i>1.490</i>",
        ):
            with self.subTest(extra=extra):
                html = tarjeta("A1", extra) + tarjeta("A2")
                resultado = proponer(parsear_html(html))
                self.assertEqual(resultado["confianza"], "revision")
                self.assertIn("precio", " ".join(resultado["motivos"]))
                self.assertEqual(resultado["reglas"]["precio"], ".precio")
                self.assertEqual(
                    [p["precio"] for p in resultado["productos"]], [1250, 1250]
                )

    def test_no_omite_tarjetas_incompletas(self):
        completas = (tarjeta("A") + tarjeta("B")).replace(
            "producto", "producto disponible"
        )
        for extra in [
            '<article class="producto"><h2>Incompleta</h2></article>',
            '<div class="producto"><h2>Incompleta</h2></div>',
            tarjeta("C").replace('<span class="sku">C</span>', ""),
            tarjeta("C").replace("$1.250", "USD 15"),
        ]:
            with self.subTest(extra=extra):
                resultado = proponer(parsear_html(completas + extra))
                self.assertEqual(resultado["confianza"], "revision")
                self.assertEqual(resultado["tarjetas"], 3)
                self.assertEqual(resultado["productos"], [])

    def test_varios_listados_no_se_combinan(self):
        html = (
            f"<main>{tarjeta('A')}{tarjeta('B')}</main>"
            f"<aside>{tarjeta('C')}{tarjeta('D')}</aside>"
        )
        resultado = proponer(parsear_html(html))
        self.assertEqual(resultado["confianza"], "revision")
        self.assertIn("listados", " ".join(resultado["motivos"]))
        self.assertEqual(resultado["productos"], [])

    def test_seleccion_fuera_del_grupo(self):
        html = (
            f'<div class="producto">Otro</div><main>{tarjeta("A")}{tarjeta("B")}</main>'
        )
        resultado = proponer(parsear_html(html))
        self.assertEqual(resultado["reglas"]["tarjeta"], "article")
        self.assertEqual(resultado["tarjetas"], 2)

    def test_sku_repetido_falla_validacion(self):
        resultado = proponer(parsear_html(tarjeta("AA") + tarjeta(" AA ")))
        self.assertEqual(resultado["confianza"], "revision")
        self.assertEqual(resultado["productos"], [])
        self.assertIn("duplicado", " ".join(resultado["motivos"]))

    def test_evidencia_insuficiente(self):
        for html in [
            "<p>Sin artículos</p>",
            tarjeta("A"),
            tarjeta("A") + tarjeta("a"),
            (tarjeta("A1") + tarjeta("B2")).replace('class="sku"', ""),
            tarjeta("A", "<h3>Título alternativo</h3>") + tarjeta("B"),
            tarjeta("A", '<small class="codigo">C3</small>') + tarjeta("B"),
        ]:
            with self.subTest(html=html):
                resultado = proponer(parsear_html(html))
                self.assertEqual(resultado["confianza"], "revision")
                self.assertTrue(resultado["motivos"])
