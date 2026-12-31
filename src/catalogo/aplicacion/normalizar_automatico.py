import json
from collections import Counter

from catalogo.configuracion import SALIDAS
from catalogo.dominio.normalizacion import normalizar_ficha


def main():
    carpeta = SALIDAS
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
