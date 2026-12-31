import argparse
import json
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from uuid import uuid4

from extraer_automatico import comprobar_permiso
from extraer_woocommerce import leer_oferta, leer_productos
from normalizar_automatico import normalizar_ficha


RUTA_WOO = "/wp-json/wc/store/v1/products"


def guardar(ruta, datos):
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporal.replace(ruta)


def continuar(tienda, archivo, limite):
    fuente = tienda.get("fuente") or ""
    if not fuente.endswith(RUTA_WOO):
        raise SystemExit("La tienda no tiene una ruta WooCommerce validada.")

    base = fuente.removesuffix(RUTA_WOO)
    if archivo.exists():
        avance = json.loads(archivo.read_text(encoding="utf-8"))
        if avance["fuente"] != fuente:
            raise SystemExit("La fuente cambió; no se mezclará con el avance anterior.")
    else:
        if tienda.get("paginas_leidas") != [1, 2]:
            raise SystemExit("Esta primera versión requiere las páginas 1 y 2 ya leídas.")
        avance = {
            "empresa_id": tienda["empresa_id"],
            "fuente": fuente,
            "paginas_leidas": [1, 2],
            "total_paginas": tienda.get("total_paginas"),
            "capturas": [],
        }

    if avance.get("pausada_429"):
        print("Tienda en pausa por un 429 anterior. No se hicieron peticiones.")
        return

    for paso in range(limite):
        pagina = avance["paginas_leidas"][-1] + 1
        total = avance.get("total_paginas")

        if avance.get("fin") or (total is not None and pagina > total):
            print("Ya se alcanzó el final informado de la búsqueda.")
            break

        if paso:
            sleep(2)

        parametros = {"search": "Toyota", "per_page": 3, "page": pagina}
        url = f"{fuente}?{urlencode(parametros)}"
        inicio_utc = datetime.now(timezone.utc).isoformat()

        try:
            comprobar_permiso(url)
            items, total_actual = leer_productos(base, parametros)
        except (URLError, OSError, ValueError) as error:
            avance["ultimo_error"] = {"pagina": pagina, "detalle": str(error)}

            if isinstance(error, HTTPError):
                avance["ultimo_error"]["http"] = error.code
                if error.code == 429:
                    avance["pausada_429"] = True
                    avance["ultimo_error"]["retry_after"] = error.headers.get("Retry-After")

            guardar(archivo, avance)
            print(f"Página {pagina}: {error}. Se conservó el avance anterior.")
            return

        productos = []
        for item in items:
            ficha = {
                "id_producto": str(item["id"]),
                "nombre": unescape(item["name"]),
                "url": item.get("permalink"),
                "tipo": item.get("type"),
                **leer_oferta(item),
            }
            productos.append(normalizar_ficha({**tienda, "fuente": url}, ficha))

        avance["paginas_leidas"].append(pagina)
        if total_actual is not None:
            avance["total_paginas"] = total_actual
        avance["fin"] = not items
        avance.pop("ultimo_error", None)
        avance["capturas"].append({
            "id_captura": str(uuid4()),
            "inicio_utc": inicio_utc,
            "empresa_id": tienda["empresa_id"],
            "pagina": pagina,
            "productos": productos,
        })

        guardar(archivo, avance)
        print(f"Página {pagina}: {len(productos)} fichas guardadas.")

    print(f"Páginas leídas: {avance['paginas_leidas']}")
    print(f"Avance: {archivo}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--solo", type=int, required=True)
    parser.add_argument("--paginas", type=int, choices=range(1, 4), default=1)
    args = parser.parse_args()

    carpeta = Path(__file__).resolve().parent / "salidas"
    reporte = json.loads(
        (carpeta / "extraccion_automatica.json").read_text(encoding="utf-8")
    )
    tienda = next(
        (fila for fila in reporte["tiendas"]
         if fila["empresa_id"] == args.solo
         and fila["estado"] == "ok"
         and fila.get("metodo") == "WooCommerce Store API"),
        None,
    )
    if tienda is None:
        raise SystemExit("El ID no corresponde a una tienda WooCommerce validada.")

    continuar(tienda, carpeta / f"avance_woo_{args.solo}.json", args.paginas)


if __name__ == "__main__":
    main()