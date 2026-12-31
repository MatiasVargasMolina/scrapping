
import json
from collections import Counter
from pathlib import Path

from normalizar_piloto import normalizar_producto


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


def main():
    carpeta = Path(__file__).resolve().parent / "salidas"
    reporte = json.loads(
        (carpeta / "extraccion_automatica.json").read_text(encoding="utf-8")
    )
    capturas = []
    excluidas = []
    resumen = Counter()

    for tienda in reporte["tiendas"]:
        if tienda["estado"] != "ok":
            continue

        if not tienda.get("id_captura") or not tienda.get("inicio_utc"):
            resumen["tiendas_sin_fecha"] += 1
            excluidas.append({
                "empresa_id": tienda["empresa_id"],
                "nombre": tienda["nombre"],
                "motivo": "sin fecha de captura",
            })
            continue

        productos = []
        for ficha in tienda["productos"]:
            try:
                productos.append(normalizar_ficha(tienda, ficha))
            except (KeyError, ValueError) as error:
                resumen["fichas_excluidas"] += 1
                excluidas.append({
                    "empresa_id": tienda["empresa_id"],
                    "nombre": ficha.get("nombre") or ficha.get("name"),
                    "motivo": str(error),
                })

        if productos:
            capturas.append({
                "id_captura": tienda["id_captura"],
                "inicio_utc": tienda["inicio_utc"],
                "empresa_id": tienda["empresa_id"],
                "productos": productos,
            })
            resumen["capturas"] += 1
            resumen["productos"] += len(productos)

    salida = carpeta / "capturas_automaticas.json"
    salida.write_text(
        json.dumps(
            {"capturas": capturas, "excluidas": excluidas, "resumen": dict(resumen)},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(dict(resumen))
    print(f"Guardado en {salida}")


if __name__ == "__main__":
    main()