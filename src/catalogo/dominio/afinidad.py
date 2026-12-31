"""Afinidad de árboles de etiquetas con raíz y sin orden de hermanos."""

from collections import Counter
from math import isfinite
from unicodedata import normalize


def _rasgos(arbol):
    etiquetas, relaciones, rutas = Counter(), Counter(), Counter()
    visitados = set()
    camino = []
    pendientes = [(arbol, 0)]
    while pendientes:
        nodo, profundidad = pendientes.pop()
        if not isinstance(nodo, dict):
            raise ValueError("Cada nodo debe ser un objeto con etiqueta.")
        if id(nodo) in visitados:
            raise ValueError("El árbol contiene un ciclo o un nodo compartido.")
        visitados.add(id(nodo))
        texto = nodo.get("etiqueta")
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("Cada etiqueta debe ser un texto no vacío.")
        hijos = nodo.get("hijos", [])
        if not isinstance(hijos, list):
            raise ValueError("Los hijos deben formar una lista.")

        etiqueta = " ".join(normalize("NFKC", texto).casefold().split())
        etiquetas[etiqueta] += 1
        # DFS conserva el prefijo común al volver a un hermano.
        del camino[profundidad:]
        if camino:
            relaciones[camino[-1], etiqueta] += 1
        camino.append(etiqueta)
        if not hijos:
            rutas[tuple(camino)] += 1
        pendientes.extend((hijo, profundidad + 1) for hijo in hijos)
    return etiquetas, relaciones, rutas


def _jaccard(a, b):
    union = (a | b).total()
    return (a & b).total() / union if union else None


def comparar_arboles(a: dict, b: dict, pesos=(1, 1, 1)) -> dict[str, float | None]:
    """Compara etiquetas, aristas y rutas. Omite métricas sin evidencia en ambos."""
    if (
        len(pesos) != 3
        or any(not isfinite(peso) or peso < 0 for peso in pesos)
        or not isfinite(sum(pesos))
    ):
        raise ValueError("Se requieren tres pesos finitos y no negativos.")
    valores = [_jaccard(x, y) for x, y in zip(_rasgos(a), _rasgos(b))]
    activos = [(p, v) for p, v in zip(pesos, valores) if v is not None]
    total = sum(p for p, _ in activos)
    if not total:
        raise ValueError("Al menos una métrica aplicable necesita un peso positivo.")
    return {
        "etiquetas": valores[0],
        "relaciones": valores[1],
        "rutas": valores[2],
        "afinidad": sum(p * v for p, v in activos) / total,
    }
