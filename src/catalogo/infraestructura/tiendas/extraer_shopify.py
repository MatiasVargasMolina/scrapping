import json
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from catalogo.infraestructura.http import descargar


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
