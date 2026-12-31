import json

from catalogo.configuracion import SALIDAS
from catalogo.dominio.normalizacion import normalizar_producto


def main():
    carpeta = SALIDAS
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
