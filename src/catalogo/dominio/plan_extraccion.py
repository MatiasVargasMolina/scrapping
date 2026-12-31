PILOTO = {
    13: ("shopify", "https://oparts.cl/"),
    51: ("woocommerce", "https://repuestospeter.com/"),
}

COLECCIONES = {
    13: "https://oparts.cl/collections/toyota",
}


def armar_plan(empresas):
    plan = []

    for empresa in empresas:
        empresa_id = empresa["id"]
        if empresa_id not in PILOTO or not empresa.get("url"):
            continue
        if empresa.get("toyota") not in {"Sí", "Confirmado"}:
            continue
        if (empresa.get("compra_web"), empresa.get("precio_publico")) != ("Sí", "Sí"):
            continue

        plataforma, base = PILOTO[empresa_id]
        plan.append({
            "empresa_id": empresa_id,
            "nombre": empresa["nombre"],
            "plataforma": plataforma,
            "url_original": empresa["url"],
            "base_extraccion": base,
            "url_coleccion": COLECCIONES.get(empresa_id),
        })

    return plan
