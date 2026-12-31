from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

from catalogo.infraestructura.http import descargar

AGENTE = "CatalogoRepuestos/0.1"


def permite_lectura(url):
    try:
        texto = descargar(urljoin(url, "/robots.txt")).decode(
            "utf-8", errors="replace"
        )
    except HTTPError as error:
        if error.code == 404:
            return True
        raise

    reglas = RobotFileParser()
    reglas.parse(texto.splitlines())
    return reglas.can_fetch(AGENTE, url)


def comprobar_permiso(url):
    if not permite_lectura(url):
        raise PermissionError(f"Ruta no permitida por robots.txt: {url}")
