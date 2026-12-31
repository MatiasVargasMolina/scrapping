import json
import unittest
from unittest.mock import patch

from scripts import sincronizar_backlog as backlog


REQUISITO = {
    "id": "REQ-010",
    "titulo": "Crear el informe",
    "prioridad": "P1",
    "criterios": ["Incluir todas las tiendas."],
}


class BacklogTest(unittest.TestCase):
    def setUp(self):
        salida = patch("builtins.print")
        self.addCleanup(salida.stop)
        salida.start()

    def test_archivo_versionado(self):
        backlog.preparar(json.loads(backlog.ARCHIVO.read_text(encoding="utf-8-sig")))

    def test_rechaza_requisitos_invalidos(self):
        for cambio in (
            {"id": "REQ1"}, {"titulo": " "}, {"criterios": []},
            {"criterios": [10]}, {"prioridad": "P9"}, {"otro": "valor"},
        ):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                backlog.preparar([{**REQUISITO, **cambio}])
        with self.assertRaisesRegex(ValueError, "repetido"):
            backlog.preparar([REQUISITO, REQUISITO])

    @patch.object(backlog, "solicitar")
    def test_validacion_predeterminada_sin_red(self, api):
        with patch("sys.argv", ["sincronizar_backlog.py"]):
            backlog.main()
        api.assert_not_called()

    @patch.object(backlog, "solicitar")
    def test_simulacion_solo_lee(self, api):
        api.return_value = []
        backlog.sincronizar(backlog.preparar([REQUISITO]), "org/repo", None)
        api.assert_called_once()
        self.assertIn("state=all", api.call_args.args[0])
        self.assertEqual(len(api.call_args.args), 2)

    @patch.object(backlog, "solicitar")
    def test_pagina_ignora_pr_y_respeta_cerrados_o_renombrados(self, api):
        issues = backlog.preparar([{**REQUISITO, "id": f"REQ-0{i}"} for i in range(10, 13)])
        api.side_effect = [
            [{"pull_request": {}, "title": "[REQ-010] PR"}] * 100,
            [
                {"title": "[REQ-011] Anterior", "state": "closed", "body": None},
                {"title": "Otro título", "body": "<!-- requisito:REQ-012 -->\nTexto"},
            ],
            {"html_url": "https://github.com/org/repo/issues/23"},
        ]
        backlog.sincronizar(issues, "org/repo", "token", crear=True)
        self.assertEqual(api.call_count, 3)
        self.assertIn("&page=2", api.call_args_list[1].args[0])
        self.assertEqual(api.call_args.args[2]["title"], "[REQ-010] Crear el informe")
        self.assertIn("- [ ] Incluir todas las tiendas.", api.call_args.args[2]["body"])

    @patch.object(backlog, "solicitar")
    def test_reintento_no_duplica(self, api):
        issues = backlog.preparar([REQUISITO])
        api.side_effect = [[], {"html_url": "url"}, [issues["REQ-010"]]]
        for _ in range(2):
            backlog.sincronizar(issues, "org/repo", "token", crear=True)
        self.assertEqual(api.call_count, 3)

    @patch.object(backlog, "solicitar")
    def test_no_crea_sin_token(self, api):
        with self.assertRaisesRegex(ValueError, "GITHUB_TOKEN"):
            backlog.sincronizar({}, "org/repo", None, crear=True)
        api.assert_not_called()
