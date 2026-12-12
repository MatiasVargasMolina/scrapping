import json
import sqlite3
from contextlib import closing
from pathlib import Path


ESQUEMA = """
CREATE TABLE IF NOT EXISTS capturas (
    id_captura TEXT PRIMARY KEY NOT NULL,
    inicio_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observaciones_precio (
    id_captura TEXT NOT NULL REFERENCES capturas (id_captura),
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    nivel TEXT NOT NULL CHECK (nivel IN ('producto', 'variante')),
    id_oferta TEXT NOT NULL,
    precio TEXT NOT NULL,
    moneda TEXT NOT NULL,
    disponible INTEGER,
    PRIMARY KEY (id_captura, empresa_id, id_producto, nivel, id_oferta)
);
"""

GUARDAR = """
INSERT INTO observaciones_precio (
    id_captura, empresa_id, id_producto, nivel, id_oferta,
    precio, moneda, disponible
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (id_captura, empresa_id, id_producto, nivel, id_oferta)
DO NOTHING;
"""


def filas_precio(captura):
    for producto in captura["productos"]:
        id_producto = producto["id_producto"]
        clave = (captura["id_captura"], producto["empresa_id"], id_producto)

        if producto["variantes"]:
            ofertas = [
                ("variante", variante["id_variante"], variante)
                for variante in producto["variantes"]
            ]
        elif producto["oferta_producto"] and not producto["variantes_pendientes"]:
            ofertas = [("producto", id_producto, producto["oferta_producto"])]
        else:
            ofertas = []

        for nivel, id_oferta, oferta in ofertas:
            if oferta.get("precio") is None or not oferta.get("moneda"):
                continue

            yield (
                *clave, nivel, id_oferta, str(oferta["precio"]),
                oferta["moneda"], oferta.get("disponible"),
            )


def importar_historial(conexion, captura):
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.executescript(ESQUEMA)

    with conexion:
        conexion.execute(
            """INSERT INTO capturas (id_captura, inicio_utc)
               VALUES (?, ?) ON CONFLICT (id_captura) DO NOTHING""",
            (captura["id_captura"], captura["inicio_utc"]),
        )
        antes = conexion.total_changes
        conexion.executemany(GUARDAR, filas_precio(captura))
        nuevas = conexion.total_changes - antes

    total = conexion.execute(
        "SELECT COUNT(*) FROM observaciones_precio WHERE id_captura = ?",
        (captura["id_captura"],),
    ).fetchone()[0]
    return nuevas, total


def main():
    carpeta = Path(__file__).resolve().parent / "salidas"
    captura = json.loads(
        (carpeta / "piloto_normalizado.json").read_text(encoding="utf-8")
    )

    with closing(sqlite3.connect(carpeta / "catalogo.sqlite3")) as conexion:
        nuevas, total = importar_historial(conexion, captura)

    print(f"Captura {captura['id_captura']}: {nuevas} nuevas; {total} guardadas.")


if __name__ == "__main__":
    main()