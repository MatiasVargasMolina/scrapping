def leer_oferta(registro):
    campos = ("sku", "precio_crudo", "precio", "moneda", "disponible")
    return {campo: registro.get(campo) for campo in campos}


def normalizar_producto(tienda, ficha):
    es_shopify = tienda["plataforma"] == "shopify"
    pendientes = ficha.get(
        "variantes_pendientes",
        not es_shopify and ficha.get("tipo") == "variable",
    )

    return {
        "empresa_id": tienda["empresa_id"],
        "plataforma": tienda["plataforma"],
        "id_producto": ficha["id_producto"],
        "nombre": ficha["nombre"],
        "url": ficha["url"],
        "oferta_producto": None if es_shopify else leer_oferta(ficha),
        "variantes_pendientes": pendientes,
        "variantes": [
            {
                "id_variante": variante["id_variante"],
                "opcion": variante.get("opcion"),
                **leer_oferta(variante),
            }
            for variante in ficha.get("variantes", [])
        ],
    }


def normalizar_magento(tienda, ficha):
    sku = ficha.get("sku")
    if not sku:
        raise ValueError("Ficha Magento sin SKU; no se puede identificar.")

    rango = ficha.get("price_range") or {}
    minimo = (rango.get("minimum_price") or {}).get("final_price")
    maximo = (rango.get("maximum_price") or {}).get("final_price")

    return {
        "empresa_id": tienda["empresa_id"],
        "plataforma": "magento",
        "id_producto": f"sku:{sku}",
        "nombre": ficha["name"],
        "url": None,
        "url_key": ficha.get("url_key"),
        "sku": sku,
        "stock_catalogo": ficha.get("stock_status"),
        "rango_catalogo": {"minimo": minimo, "maximo": maximo},
        "categoria_muestra": "accesorios" if (
            tienda["empresa_id"] == 43
            and "thule" in ficha["name"].casefold()
        ) else None,
        "oferta_producto": None,
        "variantes_pendientes": True,
        "variantes": [],
    }


def normalizar_ficha(tienda, ficha):
    if tienda["plataforma"] == "magento":
        producto = normalizar_magento(tienda, ficha)
    else:
        producto = normalizar_producto(tienda, ficha)

    producto["metodo"] = tienda.get("metodo")
    producto["fuente"] = tienda.get("fuente")
    producto["alcance"] = tienda.get("alcance")
    return producto
