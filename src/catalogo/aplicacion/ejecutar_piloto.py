import json
from datetime import datetime, timezone
from itertools import islice
from time import sleep
from urllib.error import URLError
from uuid import uuid4
from xml.etree.ElementTree import ParseError

from catalogo.configuracion import EMPRESAS, SALIDAS
from catalogo.dominio.plan_extraccion import armar_plan
from catalogo.infraestructura.tiendas.extraer_shopify import (
    extraer_producto,
    listar_fichas,
)
from catalogo.infraestructura.tiendas.extraer_woocommerce import extraer_lote
from catalogo.infraestructura.tiendas.listar_coleccion_shopify import (
    listar_fichas_coleccion,
)


def extraer_paginas_woo(base, max_paginas=2):
    vistos = set()
    productos = []
    paginas_leidas = []
    total_paginas = None

    for pagina in range(1, max_paginas + 1):
        if pagina > 1:
            sleep(1)

        lote = extraer_lote(base, pagina=pagina, limite=5)
        paginas_leidas.append(pagina)
        total_paginas = lote["total_paginas"]

        for producto in lote["productos"]:
            identificador = producto["id_producto"]
            if identificador not in vistos:
                vistos.add(identificador)
                productos.append(producto)

        if not lote["productos"]:
            break
        if total_paginas is not None and pagina >= total_paginas:
            break

    return {
        "alcance": "búsqueda Toyota",
        "paginas_leidas": paginas_leidas,
        "total_paginas": total_paginas,
        "productos": productos,
    }


def ejecutar_tienda(tienda):
    base = tienda["base_extraccion"]
    plataforma = tienda["plataforma"]

    if plataforma == "shopify":
        coleccion = tienda.get("url_coleccion")

        if coleccion:
            fichas = listar_fichas_coleccion(coleccion)
            if not fichas:
                raise ValueError("No se encontraron fichas en la colección configurada.")
            alcance = "colección Toyota, primera página"
        else:
            fichas = listar_fichas(base)
            alcance = "muestra general del sitemap"

        productos = []
        for ficha in islice(fichas, 5):
            if productos:
                sleep(1)
            productos.append(extraer_producto(ficha))

        return {"alcance": alcance, "productos": productos}

    if plataforma == "woocommerce":
        return extraer_paginas_woo(base, max_paginas=2)

    raise ValueError(f"Plataforma sin extractor: {plataforma}")


def main():
    ruta_empresas = EMPRESAS
    datos = json.loads(ruta_empresas.read_text(encoding="utf-8"))

    captura = {
        "id_captura": str(uuid4()),
        "inicio_utc": datetime.now(timezone.utc).isoformat(),
        "tiendas": [],
    }

    for tienda in armar_plan(datos["empresas"]):
        try:
            lote = ejecutar_tienda(tienda)
            total = len(lote["productos"])
            estado = "ok" if total else "sin_resultados"
            resultado = {**tienda, **lote, "estado": estado, "total": total}

            print(f"{tienda['nombre']}: {total} fichas ({estado})")
            print(f"  Alcance: {lote['alcance']}")
            if "paginas_leidas" in lote:
                print(f"  Páginas leídas: {lote['paginas_leidas']}")

        except (URLError, TimeoutError, ValueError, ParseError) as error:
            resultado = {**tienda, "estado": "error", "error": str(error)}
            print(f"{tienda['nombre']}: {error}")

        captura["tiendas"].append(resultado)

    salida = SALIDAS / "piloto.json"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(
        json.dumps(captura, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Captura: {captura['id_captura']}")
    print(f"Resultado guardado en {salida}")
