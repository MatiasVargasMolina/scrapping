"""Plantillas y resultados DOM separados de las capturas de precios."""

import json
from contextlib import contextmanager

from catalogo.infraestructura.bd import conectar, inicializar, ruta_bd


@contextmanager
def _lectura():
    """Inicializa una base nueva o anterior solo cuando falten las tablas DOM."""
    if ruta_bd().is_file():
        with conectar(solo_lectura=True) as db:
            tablas = db.execute(
                """SELECT COUNT(*) FROM sqlite_master
                   WHERE type = 'table' AND name IN ('plantillas_dom', 'resultados_dom')"""
            ).fetchone()[0]
            if tablas == 2:
                yield db
                return
    with conectar() as db:
        inicializar(db)
        yield db


def _json(valor):
    return json.dumps(valor, ensure_ascii=False, allow_nan=False)


def guardar_plantilla(nombre: str, arbol: dict, reglas: dict) -> None:
    if not isinstance(nombre, str) or not nombre.strip():
        raise ValueError("El nombre de la plantilla es obligatorio.")
    if not isinstance(arbol, dict) or not isinstance(reglas, dict):
        raise TypeError("El árbol y las reglas deben ser objetos JSON.")
    with conectar() as db:
        inicializar(db)
        nueva = db.execute(
            """INSERT INTO plantillas_dom (nombre, arbol_json, reglas_json)
               VALUES (?, ?, ?) ON CONFLICT (nombre) DO NOTHING""",
            (nombre.strip(), _json(arbol), _json(reglas)),
        )
        if not nueva.rowcount:
            raise ValueError("Ya existe una plantilla con ese nombre.")


def listar_plantillas() -> list[dict]:
    with _lectura() as db:
        filas = db.execute(
            "SELECT nombre, arbol_json, reglas_json FROM plantillas_dom ORDER BY nombre"
        )
        return [
            {"nombre": nombre, "arbol": json.loads(arbol), "reglas": json.loads(reglas)}
            for nombre, arbol, reglas in filas
        ]


def guardar_resultado(
    plantilla: str, empresa_id: int, productos: list[dict], metricas: dict
) -> int:
    if not isinstance(plantilla, str) or not plantilla.strip():
        raise ValueError("Indica el nombre de la plantilla.")
    if type(empresa_id) is not int or not 0 < empresa_id < 2**63:
        raise ValueError(
            "El identificador de empresa debe ser un entero positivo válido."
        )
    if (
        not isinstance(productos, list)
        or not productos
        or not all(isinstance(producto, dict) for producto in productos)
    ):
        raise ValueError("Se necesita una lista de productos extraídos.")
    if not isinstance(metricas, dict):
        raise TypeError("Las métricas deben ser un objeto JSON.")
    with conectar() as db:
        inicializar(db)
        registro = db.execute(
            """INSERT INTO resultados_dom
               (plantilla, empresa_id, productos_json, metricas_json)
               SELECT nombre, ?, ?, ? FROM plantillas_dom WHERE nombre = ?""",
            (empresa_id, _json(productos), _json(metricas), plantilla.strip()),
        )
        if not registro.rowcount:
            raise ValueError("La plantilla indicada no existe.")
        return registro.lastrowid


def consultar_resultado(id_resultado: int) -> dict | None:
    if type(id_resultado) is not int or not 0 < id_resultado < 2**63:
        return None
    with _lectura() as db:
        fila = db.execute(
            """SELECT id, plantilla, empresa_id, productos_json, metricas_json, fecha
               FROM resultados_dom WHERE id = ?""",
            (id_resultado,),
        ).fetchone()
    if fila is None:
        return None
    identificador, plantilla, empresa_id, productos, metricas, fecha = fila
    return {
        "id": identificador,
        "plantilla": plantilla,
        "empresa_id": empresa_id,
        "productos": json.loads(productos),
        "metricas": json.loads(metricas),
        "fecha": fecha,
    }
