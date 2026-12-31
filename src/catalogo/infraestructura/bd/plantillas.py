"""Plantillas y resultados DOM separados de las capturas de precios."""

import json
from contextlib import contextmanager

from catalogo.infraestructura.bd import conectar, inicializar, ruta_bd


@contextmanager
def _lectura(tabla):
    """Inicializa una base nueva o anterior solo cuando falten las tablas DOM."""
    if ruta_bd().is_file():
        with conectar(solo_lectura=True) as db:
            existe = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (tabla,),
            ).fetchone()
            if existe:
                yield db
                return
    with conectar() as db:
        inicializar(db)
        yield db


def _json(valor):
    return json.dumps(valor, ensure_ascii=False, allow_nan=False)


def _insertar_plantilla(db, nombre, arbol, reglas, *, reutilizar=False):
    if not isinstance(nombre, str) or not nombre.strip():
        raise ValueError("El nombre de la plantilla es obligatorio.")
    if not isinstance(arbol, dict) or not isinstance(reglas, dict):
        raise TypeError("El árbol y las reglas deben ser objetos JSON.")
    nombre = nombre.strip()
    nueva = db.execute(
        """INSERT INTO plantillas_dom (nombre, arbol_json, reglas_json)
           VALUES (?, ?, ?) ON CONFLICT (nombre) DO NOTHING""",
        (nombre, _json(arbol), _json(reglas)),
    )
    if nueva.rowcount:
        return
    if reutilizar:
        anterior, selectores = db.execute(
            "SELECT arbol_json, reglas_json FROM plantillas_dom WHERE nombre = ?",
            (nombre,),
        ).fetchone()
        if json.loads(anterior) == arbol and json.loads(selectores) == reglas:
            return
    raise ValueError("Ya existe una plantilla con ese nombre.")


def guardar_plantilla(nombre: str, arbol: dict, reglas: dict) -> None:
    with conectar() as db:
        inicializar(db)
        _insertar_plantilla(db, nombre, arbol, reglas)


def listar_plantillas() -> list[dict]:
    with _lectura("plantillas_dom") as db:
        filas = db.execute(
            "SELECT nombre, arbol_json, reglas_json FROM plantillas_dom ORDER BY nombre"
        )
        return [
            {"nombre": nombre, "arbol": json.loads(arbol), "reglas": json.loads(reglas)}
            for nombre, arbol, reglas in filas
        ]


def _validar_empresa(empresa_id):
    if type(empresa_id) is not int or not 0 < empresa_id < 2**63:
        raise ValueError(
            "El identificador de empresa debe ser un entero positivo válido."
        )


def _insertar_resultado(db, plantilla, empresa_id, productos, metricas):
    if not isinstance(plantilla, str) or not plantilla.strip():
        raise ValueError("Indica el nombre de la plantilla.")
    _validar_empresa(empresa_id)
    if (
        not isinstance(productos, list)
        or not productos
        or not all(isinstance(producto, dict) for producto in productos)
    ):
        raise ValueError("Se necesita una lista de productos extraídos.")
    if not isinstance(metricas, dict):
        raise TypeError("Las métricas deben ser un objeto JSON.")
    registro = db.execute(
        """INSERT INTO resultados_dom
           (plantilla, empresa_id, productos_json, metricas_json)
           SELECT nombre, ?, ?, ? FROM plantillas_dom WHERE nombre = ?""",
        (empresa_id, _json(productos), _json(metricas), plantilla.strip()),
    )
    if not registro.rowcount:
        raise ValueError("La plantilla indicada no existe.")
    return registro.lastrowid


def guardar_resultado(
    plantilla: str, empresa_id: int, productos: list[dict], metricas: dict
) -> int:
    with conectar() as db:
        inicializar(db)
        return _insertar_resultado(db, plantilla, empresa_id, productos, metricas)


def consultar_resultado(id_resultado: int) -> dict | None:
    if type(id_resultado) is not int or not 0 < id_resultado < 2**63:
        return None
    with _lectura("resultados_dom") as db:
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


def crear_revision(empresa_id: int, huella: str, motivo: str | None = None) -> int:
    """Guarda solo la referencia necesaria para retomar la revisión."""
    _validar_empresa(empresa_id)
    if not isinstance(huella, str) or not huella.strip():
        raise ValueError("La huella de la página es obligatoria.")
    with conectar() as db:
        inicializar(db)
        registro = db.execute(
            "INSERT INTO revisiones_dom (empresa_id, huella, motivo) VALUES (?, ?, ?)",
            (empresa_id, huella, motivo),
        )
        return registro.lastrowid


def consultar_revision(id_revision: int) -> dict | None:
    if type(id_revision) is not int or not 0 < id_revision < 2**63:
        return None
    with _lectura("revisiones_dom") as db:
        fila = db.execute(
            "SELECT id, empresa_id, huella, estado, motivo FROM revisiones_dom WHERE id = ?",
            (id_revision,),
        ).fetchone()
    if fila is None:
        return None
    revision = {
        "id": fila[0],
        "empresa_id": fila[1],
        "huella": fila[2],
        "estado": fila[3],
    }
    if fila[4]:
        revision["motivo"] = fila[4]
    return revision


def ultima_aprobada(empresa_id: int, diseno: str) -> str | None:
    """Solo una decisión explícita para la misma tienda y distribución de los campos."""
    with _lectura("revisiones_dom") as db:
        fila = db.execute(
            """SELECT plantilla FROM revisiones_dom
               WHERE empresa_id = ? AND diseno = ? AND estado = 'aprobada'
               ORDER BY id DESC LIMIT 1""",
            (empresa_id, diseno),
        ).fetchone()
    return fila[0] if fila else None


def descartar_revision(id_revision: int) -> None:
    if type(id_revision) is not int or not 0 < id_revision < 2**63:
        raise ValueError("Identificador de revisión inválido.")
    with conectar() as db:
        inicializar(db)
        cambio = db.execute(
            """UPDATE revisiones_dom SET estado = 'descartada'
               WHERE id = ? AND estado = 'pendiente'""",
            (id_revision,),
        )
        if not cambio.rowcount:
            raise ValueError("No existe una revisión pendiente con ese identificador.")


def guardar_extraccion(
    nombre: str,
    arbol: dict,
    reglas: dict,
    empresa_id: int,
    productos: list[dict],
    metricas: dict,
    id_revision: int | None = None,
    diseno: str | None = None,
) -> int:
    """Confirma plantilla, productos y posible aprobación en una sola transacción."""
    _validar_empresa(empresa_id)
    with conectar() as db:
        inicializar(db)
        if id_revision is not None:
            if type(id_revision) is not int or not 0 < id_revision < 2**63:
                raise ValueError("Identificador de revisión inválido.")
            # El cambio condicional evita que dos operadores resuelvan el mismo caso.
            cambio = db.execute(
                """UPDATE revisiones_dom SET estado = 'aprobada'
                   WHERE id = ? AND empresa_id = ? AND estado = 'pendiente'""",
                (id_revision, empresa_id),
            )
            if not cambio.rowcount:
                raise ValueError("No existe una revisión pendiente para esa empresa.")
        _insertar_plantilla(db, nombre, arbol, reglas, reutilizar=True)
        if id_revision is not None:
            db.execute(
                "UPDATE revisiones_dom SET diseno = ?, plantilla = ? WHERE id = ?",
                (diseno, nombre.strip(), id_revision),
            )
        return _insertar_resultado(db, nombre, empresa_id, productos, metricas)
