"""Comparación estructural de páginas HTML estáticas sin ejecutar JavaScript."""

from copy import deepcopy
from math import isfinite

from lxml import etree
from lxml import html as lxml_html

from catalogo.dominio.afinidad import comparar_arboles

MAX_CARACTERES = 1_000_000
MAX_ELEMENTOS = 5_000
MAX_NIVELES = 80


def _limites(cantidad, nivel):
    if cantidad > MAX_ELEMENTOS:
        raise ValueError(f"El DOM supera el límite de {MAX_ELEMENTOS} elementos.")
    if nivel > MAX_NIVELES:
        raise ValueError(f"El DOM supera el límite de {MAX_NIVELES} niveles.")


def parsear_html(html: str) -> lxml_html.HtmlElement:
    """Devuelve una copia aislada de body apta para extraer datos con XPath.

    El documento se procesa en memoria, sin red. Se cuentan los elementos del
    body antes de la limpieza. La raíz cuenta como elemento y como primer nivel.
    """
    if not isinstance(html, str) or not html.strip():
        raise ValueError("El HTML debe ser texto no vacío.")
    if len(html) > MAX_CARACTERES:
        raise ValueError(f"El HTML supera el límite de {MAX_CARACTERES} caracteres.")

    parser = lxml_html.HTMLParser(
        encoding="utf-8", no_network=True, remove_comments=True, remove_pis=True
    )
    try:
        pagina = lxml_html.document_fromstring(html.encode("utf-8"), parser=parser)
    except (etree.LxmlError, UnicodeError) as exc:
        raise ValueError("No se pudo interpretar el HTML.") from exc
    if parser.error_log.filter_from_fatals():
        raise ValueError("El analizador no pudo procesar el HTML completo.")
    cuerpo = pagina.body
    if cuerpo is None:
        raise ValueError("El HTML no contiene un cuerpo.")

    cantidad = nivel = 0
    for evento, _ in etree.iterwalk(cuerpo, events=("start", "end")):
        if evento == "start":
            cantidad += 1
            nivel += 1
            _limites(cantidad, nivel)
        else:
            nivel -= 1
    etree.strip_elements(
        cuerpo, "script", "style", "template", "noscript", with_tail=False
    )
    # Eliminar el padre con remove() dejaría el documento original accesible por XPath.
    return deepcopy(cuerpo)


def arbol_dom(raiz: lxml_html.HtmlElement) -> dict:
    """Proyecta el body ya limpio a etiquetas e hijos en orden de aparición."""
    cantidad = 0

    def proyectar(elemento, nivel):
        nonlocal cantidad
        cantidad += 1
        _limites(cantidad, nivel)
        return {
            "etiqueta": elemento.tag,
            "hijos": [proyectar(hijo, nivel + 1) for hijo in elemento],
        }

    return proyectar(raiz, 1)


def _posiciones(arbol):
    """Pares (ruta de índices, etiqueta) desde la primera bifurcación."""
    posiciones = set()
    cantidad = 0

    def visitar(nodo, ruta, ramificado):
        nonlocal cantidad
        cantidad += 1
        _limites(cantidad, len(ruta) + 1)
        if not isinstance(nodo, dict) or not isinstance(nodo.get("etiqueta"), str):
            raise ValueError("Cada nodo del DOM necesita una etiqueta de texto.")
        hijos = nodo.get("hijos", [])
        if not isinstance(hijos, list):
            raise ValueError("Los hijos del DOM deben formar una lista.")
        if ramificado:
            posiciones.add((ruta, nodo["etiqueta"]))
        for indice, hijo in enumerate(hijos):
            visitar(hijo, (*ruta, indice), ramificado or len(hijos) > 1)

    visitar(arbol, (), False)
    return posiciones


def comparar_dom(a: dict, b: dict, pesos=(1, 1, 1, 1)) -> dict[str, float | None]:
    """Media ponderada de etiquetas, relaciones, rutas y orden de los hermanos.

    El orden usa Jaccard sobre las posiciones de etiquetas a partir de la primera
    bifurcación. Si ninguna página se ramifica, el orden se omite de la media.
    Un cambio de texto o atributos no altera la puntuación.
    """
    if (
        len(pesos) != 4
        or any(not isfinite(p) or p < 0 for p in pesos)
        or not isfinite(sum(pesos))
    ):
        raise ValueError("Se requieren cuatro pesos finitos y no negativos.")
    izquierda, derecha = _posiciones(a), _posiciones(b)
    union = izquierda | derecha
    orden = len(izquierda & derecha) / len(union) if union else None
    resultado = comparar_arboles(a, b)
    resultado["orden"] = orden
    metricas = ("etiquetas", "relaciones", "rutas", "orden")
    suma = total = 0.0
    for metrica, peso in zip(metricas, pesos):
        valor = resultado[metrica]
        if valor is not None:
            suma += peso * valor
            total += peso
    if not total:
        raise ValueError("Al menos una métrica aplicable necesita un peso positivo.")
    resultado["afinidad"] = suma / total
    return resultado
