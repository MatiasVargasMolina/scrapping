"""Crea una sola vez cada issue del backlog versionado."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ARCHIVO = Path(__file__).resolve().parents[1] / "backlog" / "requisitos.json"
ID = r"REQ-[0-9]{3,}"
POR_PAGINA = 100


def preparar(requisitos):
    """Valida el lote completo antes de permitir la primera escritura."""
    if not isinstance(requisitos, list):
        raise ValueError("El backlog debe ser una lista JSON.")

    issues = {}
    for posicion, item in enumerate(requisitos, 1):
        if not isinstance(item, dict) or set(item) != {"id", "titulo", "prioridad", "criterios"}:
            raise ValueError(f"Campos incorrectos en el requisito {posicion}.")

        clave = item["id"]
        if not isinstance(clave, str) or not re.fullmatch(ID, clave):
            raise ValueError(f"ID inválido en el requisito {posicion}. Usa REQ-001 o similar.")
        if clave in issues:
            raise ValueError(f"ID repetido en el backlog ({clave}).")

        prioridad, titulo, criterios = item["prioridad"], item["titulo"], item["criterios"]
        if prioridad not in ("P0", "P1", "P2"):
            raise ValueError(f"Prioridad inválida en {clave}.")
        if not isinstance(criterios, list) or not criterios:
            raise ValueError(f"Faltan criterios en {clave}.")
        for texto in [titulo, *criterios]:
            if not isinstance(texto, str) or not texto.strip() or len(texto.splitlines()) != 1:
                raise ValueError(f"Se esperaba texto de una línea en {clave}.")

        title = f"[{clave}] {titulo.strip()}"
        body = (
            f"<!-- requisito:{clave} -->\n**Prioridad {prioridad}**\n\n"
            "### Criterios de aceptación\n\n"
            + "\n".join(f"- [ ] {criterio.strip()}" for criterio in criterios)
        )
        if len(title) > 256 or len(body) > 65536:
            raise ValueError(f"El título o cuerpo de {clave} supera el límite de GitHub.")
        issues[clave] = {"title": title, "body": body}
    return issues


def solicitar(url, token, datos=None):
    cabeceras = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    cuerpo = None
    if datos is not None:
        cabeceras["Content-Type"] = "application/json"
        cuerpo = json.dumps(datos).encode()
    with urlopen(Request(url, data=cuerpo, headers=cabeceras), timeout=30) as respuesta:
        return json.load(respuesta)


def ids_existentes(url, token):
    existentes = set()
    pagina = 1
    while True:
        # El endpoint de issues también devuelve PR. Paginar antes de filtrarlas.
        lote = solicitar(
            f"{url}?state=all&sort=created&direction=asc&per_page={POR_PAGINA}&page={pagina}",
            token,
        )
        for issue in lote:
            if "pull_request" in issue:
                continue
            marcador = re.match(rf"<!-- requisito:({ID}) -->", issue.get("body") or "")
            titulo = re.match(rf"\[({ID})\]", issue["title"])
            if marcador or titulo:
                existentes.add((marcador or titulo).group(1))
        if len(lote) < POR_PAGINA:
            return existentes
        pagina += 1


def sincronizar(issues, repo, token, crear=False):
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+", repo):
        raise ValueError("Define GITHUB_REPOSITORY con el formato propietario/repositorio.")
    if crear and not token:
        raise ValueError("Para crear issues se necesita GITHUB_TOKEN.")

    url = f"https://api.github.com/repos/{repo}/issues"
    existentes = ids_existentes(url, token)
    for clave, datos in issues.items():
        if clave in existentes:
            print(f"{clave} ya existe.")
        elif crear:
            resultado = solicitar(url, token, datos)
            print(f"{clave} creado en {resultado['html_url']}")
        else:
            print(f"Se crearía {clave}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modos = parser.add_mutually_exclusive_group()
    modos.add_argument("--validar", action="store_true", help="Solo validar el JSON (por defecto)")
    modos.add_argument("--simular", action="store_true", help="Consultar GitHub sin crear issues")
    modos.add_argument("--crear", action="store_true", help="Crear los issues que faltan en GitHub")
    args = parser.parse_args()
    try:
        issues = preparar(json.loads(ARCHIVO.read_text(encoding="utf-8-sig")))
        print(f"{len(issues)} requisitos válidos.")
        if args.simular or args.crear:
            sincronizar(
                issues,
                os.environ.get("GITHUB_REPOSITORY", ""),
                os.environ.get("GITHUB_TOKEN"),
                crear=args.crear,
            )
    except HTTPError as error:
        parser.error(f"GitHub respondió HTTP {error.code}. Revisa el repositorio y los permisos.")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
