import argparse
import json
from itertools import islice
from time import sleep
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree


def descargar(url):
    solicitud = Request(
        url,
        headers={"User-Agent": "CatalogoRepuestos/0.1"},
    )
    with urlopen(solicitud, timeout=15) as respuesta:
        return respuesta.read()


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


def extraer_producto(ficha):
    partes = urlsplit(ficha)
    endpoint = partes._replace(
        path=partes.path.rstrip("/") + ".js",
        query="",
        fragment="",
    ).geturl()

    producto = json.loads(descargar(endpoint))
    variantes = []

    for variante in producto["variants"]:
        precio_crudo = variante.get("price")
        variantes.append({
            "id_variante": str(variante["id"]),
            "sku": variante.get("sku") or None,
            "precio_crudo": precio_crudo,
            "precio": precio_crudo // 100 if precio_crudo is not None else None,
            "moneda": "CLP",  # Verificado para el piloto de Oparts.
            "disponible": variante.get("available"),
        })

    return {
        "id_producto": str(producto["id"]),
        "nombre": producto["title"],
        "url": ficha,
        "variantes": variantes,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()

    productos = []
    for ficha in islice(listar_fichas(args.url), 5):
        if productos:
            sleep(1)
        productos.append(extraer_producto(ficha))

    print(json.dumps(
        {"total": len(productos), "productos": productos},
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()