"""Acceso compartido al catálogo SQLite local."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from catalogo.configuracion import SALIDAS
from catalogo.infraestructura.bd.esquema import ESQUEMA


def ruta_bd() -> Path:
    ruta = os.getenv("CATALOGO_DB") or SALIDAS / "catalogo.sqlite3"
    return Path(ruta).expanduser().resolve()


@contextmanager
def conectar(solo_lectura: bool = False) -> Iterator[sqlite3.Connection]:
    """Abre una conexión por operación y ciérrala incluso ante errores."""
    ruta = ruta_bd()
    if not solo_lectura:
        ruta.parent.mkdir(parents=True, exist_ok=True)
    modo = "ro" if solo_lectura else "rwc"
    with closing(sqlite3.connect(f"{ruta.as_uri()}?mode={modo}", uri=True)) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        with conexion:
            yield conexion


def inicializar(conexion: sqlite3.Connection) -> None:
    """Completa las tablas faltantes sin confirmar cambios pendientes del llamador."""
    # executescript confirma transacciones anteriores de forma implícita.
    if conexion.in_transaction:
        raise ValueError("Inicializa o importa antes de abrir otra transacción.")
    conexion.execute("PRAGMA foreign_keys = ON")
    with conexion:
        conexion.executescript(f"BEGIN;\n{ESQUEMA}\nCOMMIT;")


def empresas_con_fichas() -> list[int]:
    """Consulta las empresas ya importadas sin crear una BD ni modificarla."""
    if not ruta_bd().exists():
        return []
    with conectar(solo_lectura=True) as conexion:
        tabla = conexion.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'fichas_captura'"
        ).fetchone()
        if not tabla:
            return []
        filas = conexion.execute(
            "SELECT DISTINCT empresa_id FROM fichas_captura ORDER BY empresa_id"
        )
        return [fila[0] for fila in filas]


def main() -> None:
    with conectar() as conexion:
        inicializar(conexion)
        estado = conexion.execute("PRAGMA quick_check").fetchone()[0]
        if estado != "ok":
            raise SystemExit(f"Error de integridad en SQLite: {estado}")
        huerfana = conexion.execute("PRAGMA foreign_key_check").fetchone()
        if huerfana:
            raise SystemExit(f"Referencia inválida en la tabla {huerfana[0]}.")
        total = conexion.execute("SELECT COUNT(*) FROM capturas").fetchone()[0]
    print(f"SQLite verificada en {ruta_bd()} ({total} capturas).")
