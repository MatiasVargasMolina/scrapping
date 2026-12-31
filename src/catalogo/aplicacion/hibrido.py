"""Propuestas y decisiones sobre un documento local sin almacenar su HTML."""

import hashlib
import json

from catalogo.aplicacion.adaptativo import _cuerpo, guardar_seleccion, seleccionar
from catalogo.dominio.dom import arbol_dom
from catalogo.dominio.extractor_dom import extraer_productos
from catalogo.dominio.propuestas import proponer
from catalogo.infraestructura.bd import plantillas


def _huella(html):
    return hashlib.sha256(html.encode("utf-8")).hexdigest()


def _diseno(raiz):
    # La afinidad ignora atributos. Para recordar una elección humana hay
    # que reconocer también la distribución de las clases y los itemprop.
    estructura = [
        (n.tag, len(n), sorted(n.get("class", "").split()), n.get("itemprop"))
        for n in raiz.iter()
    ]
    return _huella(json.dumps(estructura))


def _nombre(arbol, reglas):
    estructura = json.dumps([arbol, reglas], sort_keys=True)
    return "dom-" + _huella(estructura)[:16]


def _pendiente(id_revision, html):
    revision = plantillas.consultar_revision(id_revision)
    if revision is None:
        raise ValueError("Revisión inexistente.")
    if revision["estado"] != "pendiente":
        raise ValueError("La revisión ya fue resuelta.")
    if revision["huella"] != _huella(html):
        raise ValueError("El HTML cambió. Vuelve a enviar el documento original.")
    return revision


def _vista(propuesta, arbol, empresa_id, id_revision, motivo):
    if motivo:
        propuesta["motivos"].append(motivo)
        propuesta["confianza"] = "revision"
    return {
        **propuesta,
        "estado": "revision",
        "id_revision": id_revision,
        "empresa_id": empresa_id,
        "nombre_sugerido": _nombre(arbol, propuesta["reglas"]),
        "url_revision": f"/revision?id={id_revision}",
        "id_resultado": None,
    }


def analizar(
    html, empresa_id, modo="auto", pesos=(1, 1, 1, 1), umbral=0.80, margen=0.05
):
    raiz = _cuerpo(html)
    arbol = arbol_dom(raiz)
    propuesta = proponer(raiz)
    motivo_revision = None

    if modo == "auto":
        aprobada = plantillas.ultima_aprobada(empresa_id, _diseno(raiz))
        referencias = plantillas.listar_plantillas()
        if aprobada:
            referencias = [ref for ref in referencias if ref["nombre"] == aprobada]
        seleccion = seleccionar(raiz, arbol, referencias, pesos, umbral, margen)
        motivo = seleccion["motivo"]

        if motivo == "regla_validada":
            ref = next(p for p in referencias if p["nombre"] == seleccion["plantilla"])
            coincide = (
                propuesta["confianza"] == "alta"
                and propuesta["productos"] == seleccion["productos"]
            )
            if aprobada or coincide:
                seleccion["id_resultado"] = guardar_seleccion(seleccion, empresa_id)
                return {
                    **seleccion,
                    "origen": "plantilla",
                    "reglas": ref["reglas"],
                    "decision_humana_previa": bool(aprobada),
                }
            motivo_revision = (
                "Confirma que la regla existente cubre las tarjetas y campos correctos."
            )
        elif motivo in {"sin_plantillas", "afinidad_insuficiente"}:
            if propuesta["confianza"] == "alta":
                reglas = propuesta["reglas"]
                nombre = _nombre(arbol, reglas)
                identificador = plantillas.guardar_extraccion(
                    nombre,
                    arbol,
                    reglas,
                    empresa_id,
                    propuesta["productos"],
                    {"origen": "propuesta", "confianza": "alta"},
                )
                return {
                    **propuesta,
                    "estado": "extraido",
                    "origen": "propuesta",
                    "plantilla": nombre,
                    "id_resultado": identificador,
                }
        elif motivo == "plantillas_ambiguas":
            motivo_revision = "Varias plantillas cercanas superaron la validación."
        else:
            motivo_revision = "Fallaron los selectores de las plantillas cercanas."
        propuesta["candidatas"] = seleccion["candidatas"]

    identificador = plantillas.crear_revision(
        empresa_id, _huella(html), motivo_revision
    )
    return _vista(propuesta, arbol, empresa_id, identificador, motivo_revision)


def retomar(id_revision, html):
    revision = _pendiente(id_revision, html)
    raiz = _cuerpo(html)
    return _vista(
        proponer(raiz),
        arbol_dom(raiz),
        revision["empresa_id"],
        id_revision,
        revision.get("motivo"),
    )


def validar(id_revision, html, reglas):
    _pendiente(id_revision, html)
    return {"productos": extraer_productos(_cuerpo(html), reglas)}


def aprobar(id_revision, html, reglas, nombre):
    revision = _pendiente(id_revision, html)
    raiz = _cuerpo(html)
    # Nunca se confía en productos calculados en el cliente o la vista previa.
    productos = extraer_productos(raiz, reglas)
    resultado = plantillas.guardar_extraccion(
        nombre,
        arbol_dom(raiz),
        reglas,
        revision["empresa_id"],
        productos,
        {"origen": "revision_humana", "id_revision": id_revision},
        id_revision=id_revision,
        diseno=_diseno(raiz),
    )
    return {
        "estado": "aprobada",
        "id_resultado": resultado,
        "plantilla": nombre,
        "productos": productos,
    }
