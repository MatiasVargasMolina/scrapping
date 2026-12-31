import json


def leer_capturas(carpeta):
    """Lee el lote normalizado y los avances de paginación de todas las tiendas."""
    base = carpeta / "capturas_automaticas.json"
    archivos = sorted(carpeta.glob("avance_woo_*.json"))
    if base.exists() or not archivos:
        archivos.insert(0, base)

    capturas = []
    for archivo in archivos:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        capturas.extend(datos["capturas"])
    return capturas
