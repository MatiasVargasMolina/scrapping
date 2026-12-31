"""Extrae tarjetas de un DOM ya limpio usando reglas declarativas."""

import re

from lxml.html import HtmlElement

_CAMPOS = ("sku", "nombre", "precio")
_SELECTOR = re.compile(r"(?:[A-Za-z]|\.[A-Za-z_])[A-Za-z0-9_-]*")
_PRECIO = re.compile(r"(?:(?:\$|CLP) *)?([0-9]+|[1-9][0-9]{0,2}(?:\.[0-9]{3})+)")


def _coincide(nodo, selector):
    if selector.startswith("."):
        return selector[1:] in nodo.get("class", "").split()
    return nodo.tag == selector.lower()


def _precio_clp(texto):
    coincidencia = _PRECIO.fullmatch(texto)
    if not coincidencia:
        raise ValueError("Se esperaba un precio entero en CLP.")
    digitos = coincidencia.group(1).replace(".", "").lstrip("0")
    if not digitos or len(digitos) > 19 or int(digitos) > 2**63 - 1:
        raise ValueError("Precio CLP fuera de rango.")
    return int(digitos)


def _leer_tarjeta(tarjeta, reglas):
    campos = {}
    for nodo in tarjeta.iterdescendants():
        if _coincide(nodo, reglas["tarjeta"]):
            raise ValueError("Se encontraron tarjetas anidadas.")
        for campo in _CAMPOS:
            if _coincide(nodo, reglas[campo]):
                if campo in campos:
                    raise ValueError(f"Más de una coincidencia para {campo}.")
                if nodo in campos.values() or any(
                    p in campos.values() for p in nodo.iterancestors()
                ):
                    raise ValueError("Las reglas seleccionaron campos superpuestos.")
                campos[campo] = nodo

    valores = {}
    for campo in _CAMPOS:
        if campo not in campos:
            raise ValueError(f"Falta el campo {campo}.")
        texto = " ".join("".join(campos[campo].itertext()).split())
        if not any(caracter.isalnum() for caracter in texto):
            raise ValueError(f"El campo {campo} no contiene un valor.")
        valores[campo] = texto

    return {
        "sku": valores["sku"],
        "nombre": valores["nombre"],
        "precio": _precio_clp(valores["precio"]),
        "moneda": "CLP",
    }


def extraer_productos(raiz: HtmlElement, reglas: dict) -> list[dict]:
    """Devuelve el lote en orden DOM o lanza ValueError si falla una sola tarjeta."""
    if not isinstance(reglas, dict) or set(reglas) != {"tarjeta", *_CAMPOS}:
        raise ValueError("Se requieren las reglas tarjeta, sku, nombre y precio.")
    for campo, selector in reglas.items():
        if not isinstance(selector, str) or not _SELECTOR.fullmatch(selector):
            raise ValueError(
                f"Selector inválido para {campo}. Usa una etiqueta o .clase."
            )

    productos = []
    skus = set()
    for nodo in raiz.iterdescendants():
        if not _coincide(nodo, reglas["tarjeta"]):
            continue
        try:
            producto = _leer_tarjeta(nodo, reglas)
        except ValueError as error:
            raise ValueError(f"Tarjeta {len(productos) + 1}. {error}") from error
        if producto["sku"] in skus:
            raise ValueError(f"SKU duplicado en la tarjeta {len(productos) + 1}.")
        skus.add(producto["sku"])
        productos.append(producto)

    if not productos:
        raise ValueError("No se encontraron tarjetas.")
    return productos
