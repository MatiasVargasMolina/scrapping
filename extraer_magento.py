import argparse
import json
from urllib.error import URLError
from urllib.request import Request, urlopen


CONSULTA = """
query ($busqueda: String!, $pagina: Int!) {
  products(search: $busqueda, pageSize: 5, currentPage: $pagina) {
    total_count
    page_info { current_page total_pages }
    items {
      uid
      name
      sku
      url_key
      stock_status
      price_range {
        minimum_price { final_price { value currency } }
        maximum_price { final_price { value currency } }
      }
    }
  }
}
"""


def extraer_lote(url_tienda, busqueda="Toyota", pagina=1):
    cuerpo = json.dumps({
        "query": CONSULTA,
        "variables": {"busqueda": busqueda, "pagina": pagina},
    }).encode("utf-8")

    solicitud = Request(
        url_tienda.rstrip("/") + "/graphql",
        data=cuerpo,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "CatalogoRepuestos/0.1",
        },
    )

    with urlopen(solicitud, timeout=15) as respuesta:
        payload = json.load(respuesta)

    if payload.get("errors"):
        raise ValueError(payload["errors"][0].get("message", "Error GraphQL"))

    productos = (payload.get("data") or {}).get("products")
    if not isinstance(productos, dict) or not isinstance(productos.get("items"), list):
        raise ValueError("La respuesta no contiene data.products.items.")

    return productos


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--buscar", default="Toyota")
    args = parser.parse_args()

    try:
        resultado = extraer_lote(args.url, args.buscar)
    except (URLError, TimeoutError, ValueError) as error:
        raise SystemExit(f"No se pudo leer el catálogo público: {error}")

    print(json.dumps(resultado, ensure_ascii=False, indent=2))