import csv
import json
from pathlib import Path


COLUMNAS = (
    "tienda", "producto", "sku", "opcion", "tipo_de_precio",
    "precio", "minimo", "maximo", "moneda", "disponible",
    "categoria", "fecha_utc", "url_producto", "fuente",
)


def leer_json(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def seguro_excel(valor):
    if valor is None:
        return ""
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def filas_de_producto(producto):
    if producto["variantes"]:
        for variante in producto["variantes"]:
            yield {
                **variante,
                "tipo_de_precio": "Variante",
            }
    elif producto.get("rango_catalogo"):
        rango = producto["rango_catalogo"]
        minimo = rango.get("minimo") or {}
        maximo = rango.get("maximo") or {}
        yield {
            "sku": producto.get("sku"),
            "tipo_de_precio": "Rango de catálogo",
            "minimo": minimo.get("value"),
            "maximo": maximo.get("value"),
            "moneda": minimo.get("currency"),
            "disponible": {
                "IN_STOCK": True,
                "OUT_OF_STOCK": False,
            }.get(producto.get("stock_catalogo")),
        }
    else:
        oferta = producto.get("oferta_producto") or {}
        if producto["variantes_pendientes"]:
            tipo = "Precio del padre; faltan variantes"
        elif oferta.get("precio") is not None:
            tipo = "Producto"
        else:
            tipo = "Sin precio publicado"

        yield {**oferta, "tipo_de_precio": tipo}


def main():
    raiz = Path(__file__).resolve().parent
    carpeta = raiz / "salidas"
    registro = leer_json(raiz / "data" / "empresas.json")
    nombres = {e["id"]: e["nombre"] for e in registro["empresas"]}

    capturas = leer_json(carpeta / "capturas_automaticas.json")["capturas"]
    avance = carpeta / "avance_woo_66.json"
    if avance.exists():
        capturas.extend(leer_json(avance)["capturas"])

    recientes = {}
    for captura in sorted(capturas, key=lambda c: c["inicio_utc"]):
        for producto in captura["productos"]:
            clave = (producto["empresa_id"], producto["id_producto"])
            recientes[clave] = (captura, producto)

    salida = carpeta / "revision_catalogo.csv"
    filas = 0

    with salida.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS, delimiter=";")
        escritor.writeheader()

        for (empresa_id, _), (captura, producto) in sorted(recientes.items()):
            for oferta in filas_de_producto(producto):
                fila = {
                    **oferta,
                    "tienda": nombres.get(empresa_id, str(empresa_id)),
                    "producto": producto["nombre"],
                    "disponible": {True: "Sí", False: "No"}.get(
                        oferta.get("disponible"), ""
                    ),
                    "categoria": producto.get("categoria_muestra"),
                    "fecha_utc": captura["inicio_utc"],
                    "url_producto": producto.get("url"),
                    "fuente": producto.get("fuente"),
                }
                escritor.writerow({c: seguro_excel(fila.get(c)) for c in COLUMNAS})
                filas += 1

    print(f"{len(recientes)} fichas únicas; {filas} filas exportadas.")
    print(f"Archivo: {salida}")


if __name__ == "__main__":
    main()