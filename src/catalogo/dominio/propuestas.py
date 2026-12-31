"""Propone selectores de catálogo sin almacenar datos ni ejecutar código de la página."""

import re
from collections import Counter

from lxml.html import HtmlElement

from catalogo.dominio.extractor_dom import _SELECTOR, extraer_productos

_MARCAS = {
    "tarjeta": {"producto", "product", "card", "tarjeta", "item"},
    "sku": {"sku", "codigo", "código", "referencia", "mpn"},
    "nombre": {"nombre", "name", "titulo", "título", "title"},
    "precio": {"precio", "price", "amount", "monto"},
}
_CAMPOS = ("sku", "nombre", "precio")
_ANTERIOR = {"anterior", "antes", "old", "original", "tachado"}


def _palabras(texto):
    return set(re.split(r"[\s_-]+", texto.casefold()))


def _senales(nodo):
    """3 = marca explícita, 2 = etiqueta o moneda, 1 = indicio para revisar."""
    palabras = _palabras(nodo.get("class", "") + " " + nodo.get("itemprop", ""))
    datos = {c: 3 for c in _CAMPOS if palabras & _MARCAS[c]}
    if re.fullmatch("h[1-6]", nodo.tag):
        datos.setdefault("nombre", 2)
    if palabras & _ANTERIOR or nodo.tag in {"s", "del"}:
        datos["precio"] = 1
    texto = (nodo.text or "").strip()
    if re.search(r"(?:\$|\bCLP)\s*\d", texto, re.IGNORECASE):
        datos.setdefault("precio", 2)
    if not datos and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})+", texto):
        datos["precio"] = 1
    if not datos and not len(nodo) and re.fullmatch(r"[A-Za-z]+-?\d+", texto):
        datos["sku"] = 1
    return datos


def _selectores(nodo):
    opciones = {nodo.tag, *("." + clase for clase in nodo.get("class", "").split())}
    return {s for s in opciones if len(s) <= 100 and _SELECTOR.fullmatch(s)}


def _selector(campo, objetivos, frecuencias):
    # Una coincidencia en cada objetivo y ninguna fuera de ellos.
    comunes = _selectores(objetivos[0])
    for nodo in objetivos[1:]:
        comunes.intersection_update(_selectores(nodo))
    exactos = (s for s in comunes if frecuencias[s] == len(objetivos))

    def prioridad(s):
        semantico = bool(_palabras(s.lstrip(".")) & _MARCAS[campo])
        return not semantico, not s.startswith("."), len(s), s

    return min(exactos, key=prioridad, default=None)


def _grupos(nodos, senales):
    """Localiza padres con varias ramas que contienen al menos dos campos."""
    campos = {}
    grupos = []
    individual = []
    for nodo in reversed(nodos):
        ramas = [h for h in nodo if len(campos[h]) >= 2]
        if len(ramas) >= 2:
            # No aprender una regla que solo cubra a las tarjetas completas.
            etiquetas = {rama.tag for rama in ramas}
            clases = {c for rama in ramas for c in rama.get("class", "").split()}
            grupos.append(
                [
                    hijo
                    for hijo in nodo
                    if hijo.tag in etiquetas
                    or len(campos[hijo]) >= 2
                    or not clases.isdisjoint(hijo.get("class", "").split())
                ]
            )
        descendientes = set()
        for hijo in nodo:
            descendientes.update(campos[hijo])
        if len(descendientes) >= 2 and not ramas:
            individual.append(nodo)
        campos[nodo] = descendientes.union(senales[nodo])
    if grupos:
        return sorted(reversed(grupos), key=len, reverse=True)
    return [[n] for n in reversed(individual) if n is not nodos[0]]


def proponer(raiz: HtmlElement) -> dict:
    """Evalúa un body de parsear_html. Valida una única propuesta con el extractor.

    El análisis recorre el DOM acotado de abajo hacia arriba. Solo inspecciona
    en detalle las tarjetas hermanas del grupo más numeroso. Ante dudas devuelve
    razones de revisión aunque la regla produzca una vista previa válida.
    """
    dudas = []
    reglas = {}
    respuesta = {
        "confianza": "revision",
        "motivos": dudas,
        "reglas": reglas,
        "productos": [],
        "tarjetas": 0,
    }
    nodos = list(raiz.iter())
    senales = {n: _senales(n) for n in nodos}
    grupos = _grupos(nodos, senales)
    if not grupos:
        dudas.append("No se identificaron tarjetas con señales de al menos dos campos.")
        return respuesta
    tarjetas = grupos[0]
    respuesta["tarjetas"] = len(tarjetas)
    if len(grupos) > 1:
        dudas.append(
            "Hay varios listados posibles. Confirma qué grupo se debe extraer."
        )
    if len(tarjetas) < 2:
        dudas.append("Solo hay una tarjeta. Falta comprobar la repetición.")

    pagina = Counter(s for n in nodos[1:] for s in _selectores(n))
    selector = _selector("tarjeta", tarjetas, pagina)
    if selector:
        reglas["tarjeta"] = selector
    else:
        dudas.append("Ningún selector simple cubre exactamente el grupo de tarjetas.")

    frecuencias = Counter()
    objetivos = {c: [] for c in _CAMPOS}
    for tarjeta in tarjetas:
        candidatos = {c: [] for c in _CAMPOS}
        for nodo in tarjeta.iterdescendants():
            frecuencias.update(_selectores(nodo))
            for campo in senales[nodo]:
                candidatos[campo].append(nodo)

        for campo, opciones in candidatos.items():
            if not opciones:
                continue
            mejor = max(opciones, key=lambda n: senales[n][campo])
            if len(opciones) > 1:
                dudas.append(f"Hay varios valores posibles para {campo}.")
            if senales[mejor][campo] < 2:
                dudas.append(f"La evidencia de {campo} es insuficiente.")
            objetivos[campo].append(mejor)

    for campo, elementos in objetivos.items():
        if len(elementos) < len(tarjetas):
            dudas.append(f"Falta identificar {campo} en alguna tarjeta.")
            continue
        selector = _selector(campo, elementos, frecuencias)
        if selector:
            reglas[campo] = selector
        else:
            dudas.append(f"No hay un selector inequívoco para {campo}.")

    if len(reglas) == 4:
        try:
            respuesta["productos"] = extraer_productos(raiz, reglas)
        except ValueError as error:
            dudas.append(str(error))
        else:
            if len({p["sku"].casefold() for p in respuesta["productos"]}) < len(
                tarjetas
            ):
                dudas.append("Hay SKU que solo difieren en mayúsculas o minúsculas.")

    if dudas:
        respuesta["motivos"] = list(dict.fromkeys(dudas))
    else:
        respuesta["confianza"] = "alta"
        dudas.append(
            f"{len(tarjetas)} tarjetas hermanas con un selector común. "
            "Cada tarjeta tiene un SKU único, un nombre y un precio válido en CLP."
        )
    return respuesta
