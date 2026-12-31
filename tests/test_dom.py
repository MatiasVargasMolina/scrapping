import unittest

from catalogo.dominio.dom import (
    MAX_CARACTERES,
    MAX_ELEMENTOS,
    MAX_NIVELES,
    arbol_dom,
    comparar_dom,
    parsear_html,
)


def dom(html):
    return arbol_dom(parsear_html(html))


class TestDOM(unittest.TestCase):
    def test_cuerpo_aislado_con_datos_para_xpath(self):
        cuerpo = parsear_html(
            "<html><head><title>Oculto</title></head>"
            "<body><!--x--><script>oculto()</script><style>p{}</style>"
            "<noscript>oculto</noscript><template><b>oculto</b></template>"
            '<p id="nombre">Piñón<script>x</script> 2</p><br></body></html>'
        )
        self.assertEqual(cuerpo.xpath("/*"), [cuerpo])
        self.assertEqual(cuerpo.xpath('string(//p[@id="nombre"])'), "Piñón 2")
        self.assertEqual(cuerpo.xpath("//comment()"), [])
        self.assertEqual(arbol_dom(cuerpo), {
            "etiqueta": "body",
            "hijos": [{"etiqueta": "p", "hijos": []}, {"etiqueta": "br", "hijos": []}],
        })

    def test_textos_y_atributos_no_alteran_estructura(self):
        a = dom('<DIV><h1>Repuesto</h1><span class="precio">800</span></DIV>')
        b = dom('<div id="otro"><h1>Texto</h1><span>$190</span></div>')
        self.assertEqual(comparar_dom(a, b)["afinidad"], 1)

    def test_invertir_hermanos_solo_altera_orden(self):
        a = dom("<h1></h1><p></p>")
        b = dom("<p></p><h1></h1>")
        esperado = {"etiquetas": 1, "relaciones": 1, "rutas": 1, "orden": 0,
                    "afinidad": 0.75}
        self.assertEqual(comparar_dom(a, b), esperado)
        self.assertEqual(comparar_dom(b, a), esperado)
        self.assertEqual(comparar_dom(a, b, (0, 0, 0, 1))["afinidad"], 0)
        self.assertEqual(comparar_dom(a, b, (1, 1, 1, 0))["afinidad"], 1)

    def test_permutacion_de_subarboles_con_mismo_padre(self):
        a = dom("<div><h1></h1></div><div><p></p></div>")
        b = dom("<div><p></p></div><div><h1></h1></div>")
        self.assertAlmostEqual(comparar_dom(a, b)["orden"], 2 / 6)

    def test_estructura_diferente(self):
        a = dom("<div><h1></h1><p></p></div>")
        b = dom("<div><h1></h1></div><p></p>")
        resultado = comparar_dom(a, b)
        self.assertEqual(resultado["etiquetas"], 1)
        for clave in ["relaciones", "rutas", "afinidad"]:
            self.assertLess(resultado[clave], 1)

    def test_sin_bifurcaciones(self):
        a, b = dom("<body></body>"), dom("<p>Nombre</p>")
        self.assertEqual(comparar_dom(a, a)["afinidad"], 1)
        self.assertIsNone(comparar_dom(a, b)["orden"])
        with self.assertRaises(ValueError):
            comparar_dom(a, b, (0, 0, 0, 1))

    def test_pesos_invalidos(self):
        a = dom("<p></p><span></span>")
        for pesos in [(1, 1, 1), (0, 0, 0, 0), (-1, 0, 0, 2),
                      (1, 0, 0, float("nan")), (1, 1, float("inf"), 1)]:
            with self.subTest(pesos=pesos), self.assertRaises(ValueError):
                comparar_dom(a, a, pesos)

    def test_limites_incluyen_raiz(self):
        dom("<br>" * (MAX_ELEMENTOS - 1))
        dom("<div>" * (MAX_NIVELES - 1))
        dom("x" * MAX_CARACTERES)
        for html in ["", "  ", None, "<title>Sin body</title>",
                     "x" * (MAX_CARACTERES + 1), "<br>" * MAX_ELEMENTOS,
                     "<div>" * MAX_NIVELES, "<div>" * 300]:
            with self.subTest(longitud=len(html or "")), self.assertRaises(ValueError):
                parsear_html(html)

    def test_limites_tambien_para_arbol_guardado(self):
        raiz = {"etiqueta": "body"}
        profundo = raiz
        for _ in range(MAX_NIVELES):
            profundo = {"etiqueta": "div", "hijos": [profundo]}
        ancho = {"etiqueta": "body", "hijos": [{"etiqueta": "br"} for _ in range(MAX_ELEMENTOS)]}
        for arbol in [ancho, profundo]:
            with self.assertRaises(ValueError):
                comparar_dom(raiz, arbol)
