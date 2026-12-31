import unittest

from lxml import html

from catalogo.dominio.extractor_dom import extraer_productos

REGLAS = {"tarjeta": ".producto", "sku": ".sku", "nombre": "h3", "precio": ".precio"}


def documento(*tarjetas):
    return html.document_fromstring("<body>" + "".join(tarjetas) + "</body>").body


def tarjeta(sku="A1", precio="$12.900"):
    return (
        '<article class="oferta producto">'
        f'<span class="sku">{sku}</span>'
        "<h3>  Filtro\n de <b>aire</b> </h3>"
        f'<div class="precio">{precio}</div>'
        "</article>"
    )


class ExtraccionTest(unittest.TestCase):
    def test_orden_texto_anidado_y_precio(self):
        raiz = documento(
            '<div class="subproducto">Anuncio</div>',
            tarjeta(" A1 "),
            tarjeta("A2", "CLP&nbsp;12990"),
            tarjeta("A3", "12990"),
            tarjeta("A4", "$ <b>1.012.900</b>"),
        )
        productos = extraer_productos(raiz, REGLAS)
        self.assertEqual(
            productos[0],
            {
                "sku": "A1",
                "nombre": "Filtro de aire",
                "precio": 12900,
                "moneda": "CLP",
            },
        )
        self.assertEqual([p["sku"] for p in productos], ["A1", "A2", "A3", "A4"])
        self.assertEqual(
            [p["precio"] for p in productos], [12900, 12990, 12990, 1012900]
        )

    def test_seleccion_por_etiqueta(self):
        reglas = {**REGLAS, "tarjeta": "ARTICLE", "sku": "span"}
        self.assertEqual(
            extraer_productos(documento(tarjeta()), reglas)[0]["sku"], "A1"
        )

    def test_rechaza_selectores_compuestos_y_expresiones(self):
        for selector in (
            "",
            ".",
            "#sku",
            ".sku .dato",
            "div.sku",
            "//span",
            "*",
            "[id]",
            None,
            3,
        ):
            with (
                self.subTest(selector=selector),
                self.assertRaisesRegex(ValueError, "Selector"),
            ):
                extraer_productos(documento(tarjeta()), {**REGLAS, "sku": selector})

    def test_rechaza_reglas_incompletas_o_con_campos_extra(self):
        for reglas in (None, [], {"tarjeta": ".producto"}, {**REGLAS, "otra": "p"}):
            with self.subTest(reglas=reglas), self.assertRaises(ValueError):
                extraer_productos(documento(tarjeta()), reglas)

    def test_sin_tarjetas(self):
        with self.assertRaisesRegex(ValueError, "No se encontraron"):
            extraer_productos(
                documento('<p class="productos">Sin resultados</p>'), REGLAS
            )

    def test_falla_el_lote_si_la_segunda_tarjeta_es_incompleta_o_ambigua(self):
        for segunda in (
            tarjeta("B").replace("h3", "p"),
            tarjeta("B").replace("precio", "otra"),
            tarjeta("B").replace("</article>", "<h3>Otra</h3></article>"),
            tarjeta("  "),
            tarjeta("B").replace("Filtro", "").replace("aire", "").replace("de", ""),
            tarjeta("B").replace("<h3>", '<h3 class="sku">'),
            tarjeta("B").replace("</article>", tarjeta("C") + "</article>"),
        ):
            with (
                self.subTest(segunda=segunda),
                self.assertRaisesRegex(ValueError, "Tarjeta 2"),
            ):
                extraer_productos(documento(tarjeta(), segunda), REGLAS)

    def test_superposicion_de_campos(self):
        for regla in ("h3", "b"):
            with (
                self.subTest(regla=regla),
                self.assertRaisesRegex(ValueError, "superpuestos"),
            ):
                extraer_productos(documento(tarjeta()), {**REGLAS, "sku": regla})

    def test_precio_invalido_o_moneda_distinta(self):
        for precio in (
            "0",
            "-1",
            "12,90",
            "1.2",
            "$1.23.456",
            "$1 $2",
            "USD 10",
            "100 CLP",
            "Gratis",
            str(2**63),
        ):
            with (
                self.subTest(precio=precio),
                self.assertRaisesRegex(ValueError, "Tarjeta 2"),
            ):
                extraer_productos(documento(tarjeta(), tarjeta("B", precio)), REGLAS)

    def test_rechaza_sku_duplicado_tras_normalizar_espacios(self):
        with self.assertRaisesRegex(ValueError, "SKU duplicado"):
            extraer_productos(documento(tarjeta("A B"), tarjeta(" A  B ")), REGLAS)
