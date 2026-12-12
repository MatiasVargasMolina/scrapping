import json
import sys
from decimal import Decimal
from html import unescape
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def leer_productos(url_tienda, parametros):
    ruta = "/wp-json/wc/store/v1/products"
    url = f"{url_tienda.rstrip('/')}{ruta}?{urlencode(parametros)}"
    solicitud = Request(url, headers={"User-Agent": "CatalogoRepuestos/0.1"})

    with urlopen(solicitud, timeout=15) as respuesta:
        items = json.load(respuesta)
        paginas = respuesta.headers.get("X-WP-TotalPages")

    if not isinstance(items, list):
        raise ValueError("La respuesta no contiene una lista de productos.")

    return items, int(paginas) if paginas else None


def leer_oferta(item):
    precios = item.get("prices") or {}
    crudo = precios.get("price")
    decimales = precios.get("currency_minor_unit")
    precio = None

    if crudo not in (None, "") and isinstance(decimales, int):
        monto = Decimal(crudo).scaleb(-decimales)
        precio = int(monto) if monto == monto.to_integral_value() else str(monto)

    return {
        "sku": unescape(item.get("sku") or "") or None,
        "precio_crudo": crudo,
        "precio": precio,
        "moneda": precios.get("currency_code"),
        "disponible": item.get("is_in_stock"),
    }


def extraer_lote(url_tienda, pagina=1, limite=5):
    items, total_paginas = leer_productos(
        url_tienda, {"search": "Toyota", "page": pagina, "per_page": limite}
    )
    productos = []

    for item in items:
        variantes = []
        pendientes = False

        if item.get("type") == "variable":
            hijos, paginas_hijos = leer_productos(url_tienda, {
                "type": "variation",
                "parent": item["id"],
                "per_page": 10,
            })
            variantes = [
                {
                    "id_variante": str(hijo["id"]),
                    "opcion": unescape(hijo.get("variation") or "") or None,
                    **leer_oferta(hijo),
                }
                for hijo in hijos
            ]
            pendientes = not variantes or paginas_hijos != 1

        productos.append({
            "id_producto": str(item["id"]),
            "nombre": unescape(item["name"]),
            "url": item.get("permalink"),
            "tipo": item.get("type"),
            **leer_oferta(item),
            "variantes": variantes,
            "variantes_pendientes": pendientes,
        })

    return {
        "pagina": pagina,
        "total_paginas": total_paginas,
        "total": len(productos),
        "productos": productos,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Uso: py -3 extraer_woocommerce.py https://tienda.cl/")
    print(json.dumps(extraer_lote(sys.argv[1]), ensure_ascii=False, indent=2))