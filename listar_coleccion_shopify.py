from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from extraer_shopify import descargar


class EnlacesDeProducto(HTMLParser):
    def __init__(self, url_coleccion):
        super().__init__()
        self.url_coleccion = url_coleccion
        self.dominio = urlsplit(url_coleccion).netloc
        self.fichas = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return

        href = dict(attrs).get("href")
        if not href:
            return

        url = urlsplit(urljoin(self.url_coleccion, href))
        if url.scheme != "https" or url.netloc != self.dominio:
            return

        partes = url.path.strip("/").split("/")
        if len(partes) == 2 and partes[0] == "products":
            ficha = url._replace(query="", fragment="").geturl()
            self.fichas[ficha] = None


def listar_fichas_coleccion(url_coleccion):
    parser = EnlacesDeProducto(url_coleccion)
    html = descargar(url_coleccion).decode("utf-8", errors="replace")
    parser.feed(html)
    return list(parser.fichas)


if __name__ == "__main__":
    url = "https://oparts.cl/collections/toyota"
    fichas = listar_fichas_coleccion(url)

    print(f"{len(fichas)} enlaces de producto en la primera página.")
    for ficha in fichas[:5]:
        print(ficha)