from html import unescape
from time import sleep
from urllib.parse import urlencode

from catalogo.infraestructura.tiendas.extraer_woocommerce import (
    leer_oferta,
    leer_productos,
)


def extraer_muestra_woo(base, comprobar_permiso, max_paginas=2, por_pagina=3):
    ruta = f"{base.rstrip('/')}/wp-json/wc/store/v1/products"
    productos = []
    vistos = set()
    paginas_leidas = []
    total_paginas = None

    for pagina in range(1, max_paginas + 1):
        if pagina > 1:
            sleep(2)

        parametros = {"search": "Toyota", "per_page": por_pagina, "page": pagina}
        url = f"{ruta}?{urlencode(parametros)}"
        comprobar_permiso(url)
        items, total_paginas = leer_productos(base, parametros)
        paginas_leidas.append(pagina)

        for item in items:
            identificador = str(item["id"])
            if identificador in vistos:
                continue

            vistos.add(identificador)
            productos.append({
                "id_producto": identificador,
                "nombre": unescape(item["name"]),
                "url": item.get("permalink"),
                "tipo": item.get("type"),
                **leer_oferta(item),
            })

        if not items or (total_paginas is not None and pagina >= total_paginas):
            break

    return {
        "metodo": "WooCommerce Store API",
        "fuente": ruta,
        "alcance": "búsqueda Toyota por páginas; sin expandir variantes",
        "paginas_leidas": paginas_leidas,
        "total_paginas": total_paginas,
        "productos": productos,
    }
