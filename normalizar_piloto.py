import json
from pathlib import Path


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


def main():
    carpeta = Path(__file__).resolve().parent / "salidas"
    piloto = json.loads((carpeta / "piloto.json").read_text(encoding="utf-8"))

    productos = [
        normalizar_producto(tienda, ficha)
        for tienda in piloto["tiendas"]
        if tienda["estado"] == "ok"
        for ficha in tienda["productos"]
    ]

    normalizado = {
        "id_captura": piloto["id_captura"],
        "inicio_utc": piloto["inicio_utc"],
        "productos": productos,
    }

    salida = carpeta / "piloto_normalizado.json"
    salida.write_text(
        json.dumps(normalizado, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    pendientes = sum(p["variantes_pendientes"] for p in productos)
    print(f"Captura: {normalizado['id_captura']}")
    print(f"{len(productos)} productos; {pendientes} con variantes pendientes.")
    print(f"Guardado en {salida}")


if __name__ == "__main__":
    main()