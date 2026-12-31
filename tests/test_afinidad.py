import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from catalogo.cli import main
from catalogo.dominio.afinidad import comparar_arboles


def nodo(etiqueta, *hijos):
    return {"etiqueta": etiqueta, "hijos": list(hijos)}


class TestAfinidad(unittest.TestCase):
    def setUp(self):
        self.a = nodo("Auto", nodo("Frenos", nodo("Pastillas")), nodo("Motor"))
        self.b = nodo("Auto", nodo("Frenos"), nodo("Motor", nodo("Pastillas")))

    def test_igualdad_y_reordenamiento(self):
        otro = nodo(" AUTO  ", nodo("motor"), nodo("Frenos", nodo("pastillas")))
        self.assertEqual(comparar_arboles(self.a, self.a)["afinidad"], 1)
        self.assertEqual(comparar_arboles(self.a, otro)["afinidad"], 1)

    def test_normalizacion_unicode_y_espacios(self):
        a, b = nodo("Árbol  A"), nodo("A\u0301RBOL\tＡ")
        self.assertEqual(comparar_arboles(a, b)["afinidad"], 1)

    def test_cambio_de_padre(self):
        esperado = {"etiquetas": 1, "relaciones": 0.5, "rutas": 0, "afinidad": 0.5}
        self.assertEqual(comparar_arboles(self.a, self.b), esperado)
        self.assertEqual(comparar_arboles(self.b, self.a), esperado)
        self.assertEqual(comparar_arboles(self.a, self.b, (1, 1, 2))["afinidad"], 0.375)

    def test_relaciones_dirigidas(self):
        a, b = nodo("A", nodo("B")), nodo("B", nodo("A"))
        self.assertEqual(comparar_arboles(a, b)["relaciones"], 0)

    def test_repeticiones(self):
        a, b = nodo("A", nodo("B")), nodo("A", nodo("B"), nodo("B"))
        resultado = comparar_arboles(a, b)
        self.assertAlmostEqual(resultado["etiquetas"], 2 / 3)
        self.assertEqual(resultado["relaciones"], 0.5)
        self.assertEqual(resultado["rutas"], 0.5)

    def test_sin_aristas(self):
        a, b = {"etiqueta": "a"}, {"etiqueta": "b"}
        self.assertEqual(comparar_arboles(a, a)["afinidad"], 1)
        resultado = comparar_arboles(a, b)
        self.assertIsNone(resultado["relaciones"])
        self.assertEqual(resultado["afinidad"], 0)
        self.assertEqual(comparar_arboles(a, self.a)["relaciones"], 0)
        with self.assertRaises(ValueError):
            comparar_arboles(a, b, (0, 1, 0))

    def test_arboles_invalidos(self):
        ciclo = nodo("A")
        ciclo["hijos"].append(ciclo)
        for dato in [ciclo, {}, [], nodo(" "), nodo(2), nodo("a", 2),
                     {"etiqueta": "x", "hijos": None}]:
            with self.subTest(dato=dato), self.assertRaises(ValueError):
                comparar_arboles(self.a, dato)

    def test_pesos_invalidos(self):
        for pesos in [(0, 0, 0), (1, -1, 1), (1,), (float("nan"), 0, 1),
                      (1, 1, float("inf"))]:
            with self.subTest(pesos=pesos), self.assertRaises(ValueError):
                comparar_arboles(self.a, self.b, pesos)

    def test_cli(self):
        with TemporaryDirectory() as carpeta:
            a, b = Path(carpeta) / "a.json", Path(carpeta) / "b.json"
            a.write_text(json.dumps(self.a), encoding="utf-8-sig")
            b.write_text(json.dumps(self.b), encoding="utf-8")
            with redirect_stdout(io.StringIO()) as salida:
                main(["afinidad", str(a), str(b), "--pesos", "1", "1", "2"])
            self.assertEqual(json.loads(salida.getvalue())["afinidad"], 0.375)
