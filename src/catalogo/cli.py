"""Comandos del catálogo de repuestos."""

import argparse
import json
import sqlite3
from itertools import islice
from pathlib import Path
from time import sleep

from catalogo.aplicacion import (
    actualizar_catalogo,
    continuar_woocommerce,
    diagnosticar_fuentes,
    diagnostico,
    ejecutar_piloto,
    exportar_excel,
    extraer_automatico,
    normalizar_automatico,
    normalizar_piloto,
)
from catalogo.configuracion import EMPRESAS
from catalogo.dominio.afinidad import comparar_arboles
from catalogo.dominio.plan_extraccion import COLECCIONES, armar_plan
from catalogo.infraestructura import bd
from catalogo.infraestructura.bd import (
    importar_automatico,
    importar_historial,
    importar_sqlite,
)
from catalogo.infraestructura.tiendas import (
    extraer_magento,
    extraer_shopify,
    extraer_woocommerce,
)
from catalogo.infraestructura.tiendas.listar_coleccion_shopify import (
    listar_fichas_coleccion,
)


def _json(datos):
    print(json.dumps(datos, ensure_ascii=False, indent=2))


def _plan():
    datos = json.loads(EMPRESAS.read_text(encoding="utf-8-sig"))
    _json(armar_plan(datos["empresas"]))


def _afinidad(a, b, pesos):
    arboles = [json.loads(ruta.read_text(encoding="utf-8-sig")) for ruta in (a, b)]
    _json(comparar_arboles(*arboles, pesos=pesos))


def _comparar_html(a, b, pesos):
    from catalogo.aplicacion.adaptativo import comparar_html

    _json(
        comparar_html(
            a.read_text(encoding="utf-8-sig"), b.read_text(encoding="utf-8-sig"), pesos
        )
    )


def _shopify(url):
    productos = []
    for ficha in islice(extraer_shopify.listar_fichas(url), 5):
        if productos:
            sleep(1)
        productos.append(extraer_shopify.extraer_producto(ficha))
    _json({"total": len(productos), "productos": productos})


def _coleccion(url):
    fichas = listar_fichas_coleccion(url)
    print(f"{len(fichas)} enlaces de producto en la primera página.")
    for ficha in fichas[:5]:
        print(ficha)


def _positivo(valor):
    if int(valor) < 1:
        raise argparse.ArgumentTypeError("Debe ser mayor que cero.")
    return int(valor)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="catalogo", description=__doc__)
    comandos = parser.add_subparsers(required=True, metavar="comando")

    def registrar(nombre, funcion, ayuda):
        sub = comandos.add_parser(nombre, help=ayuda, description=ayuda)
        sub.set_defaults(ejecutar=funcion)
        return sub

    registrar("iniciar_bd", bd.main, "Crear o comprobar el catálogo SQLite.")
    registrar(
        "importar_automatico", importar_automatico.main, "Guardar capturas y precios."
    )
    registrar(
        "importar_historial", importar_historial.main, "Guardar precios del piloto."
    )
    registrar(
        "importar_sqlite",
        importar_sqlite.main,
        "Guardar productos y variantes del piloto.",
    )
    registrar(
        "actualizar_catalogo",
        actualizar_catalogo.main,
        "Consultar tiendas ya importadas.",
    )
    registrar("exportar_excel", exportar_excel.main, "Exportar las fichas a CSV.")
    registrar("diagnostico", diagnostico.main, "Consultar la tienda de prueba.")
    registrar("plan_extraccion", _plan, "Ver las tiendas piloto.")
    registrar("ejecutar_piloto", ejecutar_piloto.main, "Extraer los datos del piloto.")
    registrar(
        "normalizar_piloto", normalizar_piloto.main, "Normalizar la muestra piloto."
    )
    registrar(
        "normalizar_automatico", normalizar_automatico.main, "Normalizar la extracción."
    )

    sub = registrar(
        "diagnosticar_fuentes", diagnosticar_fuentes.ejecutar, "Detectar plataformas."
    )
    sub.add_argument("--limite", type=_positivo, default=5)
    sub.add_argument("--pausar", type=int, nargs="*", default=[])

    sub = registrar(
        "extraer_automatico",
        extraer_automatico.ejecutar,
        "Extraer muestras de tiendas detectadas.",
    )
    sub.add_argument("--limite", type=_positivo, default=3)
    sub.add_argument("--reanudar", action="store_true")
    sub.add_argument("--solo", type=int, nargs="+", metavar="ID")

    sub = registrar(
        "continuar_woocommerce",
        continuar_woocommerce.ejecutar,
        "Continuar la paginación.",
    )
    sub.add_argument("--solo", type=int, required=True)
    sub.add_argument("--paginas", type=int, choices=range(1, 4), default=1)

    sub = registrar("extraer_shopify", _shopify, "Consultar el sitemap de Shopify.")
    sub.add_argument("url")
    sub = registrar(
        "listar_coleccion_shopify", _coleccion, "Listar fichas en una colección."
    )
    sub.add_argument("url", nargs="?", default=COLECCIONES[13])
    sub = registrar(
        "extraer_woocommerce",
        lambda url: _json(extraer_woocommerce.extraer_lote(url)),
        "Consultar una página de WooCommerce.",
    )
    sub.add_argument("url")
    sub = registrar(
        "extraer_magento",
        lambda url, buscar: _json(extraer_magento.extraer_lote(url, buscar)),
        "Buscar en Magento.",
    )
    sub.add_argument("url")
    sub.add_argument("--buscar", default="Toyota")

    sub = registrar("afinidad", _afinidad, "Comparar dos árboles de etiquetas en JSON.")
    sub.add_argument("a", type=Path)
    sub.add_argument("b", type=Path)
    sub.add_argument(
        "--pesos",
        type=float,
        nargs=3,
        default=(1, 1, 1),
        metavar=("ETIQUETAS", "RELACIONES", "RUTAS"),
        help="Pesos relativos (1 1 1).",
    )

    sub = registrar(
        "comparar_html", _comparar_html, "Comparar dos archivos HTML estáticos."
    )
    sub.add_argument("a", type=Path)
    sub.add_argument("b", type=Path)
    sub.add_argument(
        "--pesos",
        type=float,
        nargs=4,
        default=(1, 1, 1, 1),
        metavar=("ETIQUETAS", "RELACIONES", "RUTAS", "ORDEN"),
    )

    opciones = vars(parser.parse_args(argv))
    ejecutar = opciones.pop("ejecutar")
    try:
        ejecutar(**opciones)
    except (OSError, ValueError, sqlite3.Error, RecursionError) as error:
        parser.error(str(error))
