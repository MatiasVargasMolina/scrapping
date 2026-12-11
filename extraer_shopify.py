import json
import sys
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from itertools import islice
from time import sleep

def descargar(url):
    solicitud = Request(url, headers={"User-Agent": "CatalogoRepuestos/0.1"})
    with urlopen(solicitud, timeout=15) as respuesta:
        return respuesta.read()


def extraer_muestra(url_tienda):
    indice = ElementTree.fromstring(descargar(urljoin(url_tienda, "/sitemap.xml")))

    sitemap_productos = next(
        (loc.text for loc in indice.findall("{*}sitemap/{*}loc")
         if loc.text and "sitemap_products" in urlsplit(loc.text).path),
        None,
    )
    if not sitemap_productos:
        raise ValueError("El índice no mostró un sitemap de productos.")

    mapa = ElementTree.fromstring(descargar(sitemap_productos))
    ficha = next(
        (loc.text for loc in mapa.findall("{*}url/{*}loc")
         if loc.text and "/products/" in urlsplit(loc.text).path),
        None,
    )
    if not ficha:
        raise ValueError("El sitemap no mostró fichas de productos.")

    partes = urlsplit(ficha)
    endpoint = partes._replace(
        path=partes.path.rstrip("/") + ".js", query="", fragment=""
    ).geturl()
    producto = json.loads(descargar(endpoint))

    return {
        "nombre": producto["title"],
        "url": ficha,
        "variantes": [
            {
                "sku": variante.get("sku"),
                "precio_crudo": variante.get("price"),
                "disponible": variante.get("available"),
                "precio": variante["price"] // 100 if variante.get("price") is not None else None,
                "moneda": "CLP",  # Verificado para esta prueba en Oparts.
            }
            for variante in producto["variants"]
        ],
    }
def extraer_producto(ficha):
    partes = urlsplit(ficha)
    endpoint = partes._replace(
        path=partes.path.rstrip("/") + ".js",
        query="",
        fragment="",
    ).geturl()
    producto = json.loads(descargar(endpoint))

    return {
        "nombre": producto["title"],
        "url": ficha,
        "variantes": [
            {
                "sku": variante.get("sku"),
                "precio_crudo": variante.get("price"),
                "precio": (
                    variante["price"] // 100
                    if variante.get("price") is not None
                    else None
                ),
                "moneda": "CLP",  # Para esta prueba en Oparts.
                "disponible": variante.get("available"),
            }
            for variante in producto["variants"]
        ],
    }

def listar_fichas(url_tienda):
    indice = ElementTree.fromstring(
        descargar(urljoin(url_tienda, "/sitemap.xml"))
    )
    vistas = set()

    for loc in indice.findall("{*}sitemap/{*}loc"):
        sitemap = (loc.text or "").strip()
        if "sitemap_products" not in urlsplit(sitemap).path:
            continue

        mapa = ElementTree.fromstring(descargar(sitemap))
        for nodo in mapa.findall("{*}url/{*}loc"):
            ficha = (nodo.text or "").strip()
            if "/products/" in urlsplit(ficha).path and ficha not in vistas:
                vistas.add(ficha)
                yield ficha
if __name__ == "__main__":
    productos = []
    for ficha in islice(listar_fichas(sys.argv[1]), 5):
        if productos:
            sleep(1)
        productos.append(extraer_producto(ficha))

    print(json.dumps(
        {"total": len(productos), "productos": productos},
        ensure_ascii=False,
        indent=2,
    ))