# detector.py

REGLAS = {
    "shopify": ("shopify.theme", "/cdn/shop/"),
    "magento": ("text/x-magento-init", "data-mage-init"),
    "woocommerce": ("/wp-content/plugins/woocommerce/",),
}


def detectar_tecnologia(html: str) -> tuple[str, list[str]]:
    contenido = html.lower()
    coincidencias = {
        plataforma: [marca for marca in marcas if marca in contenido]
        for plataforma, marcas in REGLAS.items()
    }
    candidatas = [
        plataforma for plataforma, marcas in coincidencias.items() if marcas
    ]
    senales = [
        f"{plataforma}: {marca}"
        for plataforma in candidatas
        for marca in coincidencias[plataforma]
    ]

    if len(candidatas) == 1:
        return candidatas[0], senales

    # Sin señales o con señales de más de una plataforma.
    return "desconocida", senales
