"""Selección conservadora de extractores para catálogos HTML estáticos."""

from math import isfinite

from catalogo.dominio.dom import arbol_dom, comparar_dom, parsear_html
from catalogo.dominio.extractor_dom import extraer_productos
from catalogo.infraestructura.bd import plantillas


def _cuerpo(html):
    raiz = parsear_html(html)
    if len(raiz) == 0:
        raise ValueError(
            "Se necesita HTML con elementos en body. Envía el contenido de la página."
        )
    return raiz


def comparar_html(html_a, html_b, pesos=(1, 1, 1, 1)):
    a = arbol_dom(_cuerpo(html_a))
    b = arbol_dom(_cuerpo(html_b))
    return comparar_dom(a, b, pesos)


def registrar(nombre, html, reglas):
    raiz = _cuerpo(html)
    productos = extraer_productos(raiz, reglas)
    plantillas.guardar_plantilla(nombre, arbol_dom(raiz), reglas)
    return {"nombre": nombre, "productos_validados": len(productos)}


def seleccionar(raiz, arbol, referencias, pesos, umbral, margen):
    """Evalúa las referencias disponibles sin persistir productos."""
    if not all(isfinite(x) and 0 <= x <= 1 for x in (umbral, margen)):
        raise ValueError("Umbral y margen deben estar entre 0 y 1.")
    candidatas = []
    reglas = {}
    for plantilla in referencias:
        nombre = plantilla["nombre"]
        reglas[nombre] = plantilla["reglas"]
        metricas = comparar_dom(plantilla["arbol"], arbol, pesos)
        candidatas.append({"plantilla": nombre, **metricas})

    candidatas.sort(key=lambda c: (-c["afinidad"], c["plantilla"]))
    respuesta = {
        "estado": "revision",
        "plantilla": None,
        "parametros": {"umbral": umbral, "margen": margen, "pesos": list(pesos)},
        "candidatas": candidatas,
        "productos": [],
        "id_resultado": None,
    }
    if not candidatas:
        return {**respuesta, "motivo": "sin_plantillas"}
    mejor = candidatas[0]["afinidad"]
    if mejor < umbral:
        return {**respuesta, "motivo": "afinidad_insuficiente"}

    validas = []
    for candidata in candidatas:
        if candidata["afinidad"] < umbral or candidata["afinidad"] < mejor - margen:
            break
        try:
            productos = extraer_productos(raiz, reglas[candidata["plantilla"]])
        except ValueError as error:
            candidata.update(valida=False, detalle=str(error))
        else:
            candidata.update(valida=True)
            validas.append((candidata, productos))

    if not validas:
        return {**respuesta, "motivo": "extraccion_invalida"}
    if len(validas) > 1:
        return {**respuesta, "motivo": "plantillas_ambiguas"}

    elegida, productos = validas[0]
    nombre = elegida["plantilla"]
    respuesta.update(
        estado="extraido",
        motivo="regla_validada",
        plantilla=nombre,
        productos=productos,
    )
    return respuesta


def guardar_seleccion(respuesta, empresa_id):
    nombre = respuesta["plantilla"]
    elegida = next(c for c in respuesta["candidatas"] if c["plantilla"] == nombre)
    metricas = {
        k: elegida[k] for k in ("etiquetas", "relaciones", "rutas", "orden", "afinidad")
    }
    metricas.update(respuesta["parametros"])
    return plantillas.guardar_resultado(
        nombre, empresa_id, respuesta["productos"], metricas
    )


def extraer(
    html, empresa_id, pesos=(1, 1, 1, 1), umbral=0.80, margen=0.05, guardar=True
):
    """Valida a los candidatos cercanos al máximo antes de decidir y persistir."""
    raiz = _cuerpo(html)
    respuesta = seleccionar(
        raiz, arbol_dom(raiz), plantillas.listar_plantillas(), pesos, umbral, margen
    )
    if guardar and respuesta["estado"] == "extraido":
        respuesta["id_resultado"] = guardar_seleccion(respuesta, empresa_id)
    return respuesta
