import unittest

from catalogo.dominio.detector import detectar_tecnologia


class TestDetector(unittest.TestCase):
    def test_plataformas(self):
        casos = [
            ('<script>Shopify.theme = {};</script>', "shopify"),
            ('<script type="text/x-magento-init">{}</script>', "magento"),
            ('<link href="/wp-content/plugins/woocommerce/main.css">', "woocommerce"),
        ]

        for html, esperado in casos:
            with self.subTest(plataforma=esperado):
                plataforma, senales = detectar_tecnologia(html)
                self.assertEqual(plataforma, esperado)
                self.assertTrue(senales)

    def test_wordpress_no_implica_woocommerce(self):
        html = '<link href="/wp-content/themes/tema/style.css">'
        self.assertEqual(detectar_tecnologia(html), ("desconocida", []))

    def test_senales_mezcladas(self):
        html = '<img src="/cdn/shop/logo.png"><div data-mage-init="{}"></div>'
        plataforma, senales = detectar_tecnologia(html)
        self.assertEqual(plataforma, "desconocida")
        self.assertEqual(len(senales), 2)
