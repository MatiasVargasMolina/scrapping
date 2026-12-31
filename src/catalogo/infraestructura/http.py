from urllib.request import Request, urlopen


def descargar(url):
    solicitud = Request(
        url,
        headers={"User-Agent": "CatalogoRepuestos/0.1"},
    )
    with urlopen(solicitud, timeout=15) as respuesta:
        return respuesta.read()
