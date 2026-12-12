import json
import sqlite3
from contextlib import closing
from pathlib import Path


ESQUEMA = """
CREATE TABLE IF NOT EXISTS productos (
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    plataforma TEXT NOT NULL,
    nombre TEXT NOT NULL,
    url TEXT,
    sku_padre TEXT,
    precio_padre TEXT,
    moneda_padre TEXT,
    disponible_padre INTEGER,
    variantes_pendientes INTEGER NOT NULL,
    PRIMARY KEY (empresa_id, id_producto)
);

CREATE TABLE IF NOT EXISTS variantes (
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    id_variante TEXT NOT NULL,
    opcion TEXT,
    sku TEXT,
    precio TEXT,
    moneda TEXT,
    disponible INTEGER,
    PRIMARY KEY (empresa_id, id_producto, id_variante),
    FOREIGN KEY (empresa_id, id_producto)
        REFERENCES productos (empresa_id, id_producto)
);
"""

GUARDAR_PRODUCTO = """
INSERT INTO productos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (empresa_id, id_producto) DO UPDATE SET
    plataforma = excluded.plataforma,
    nombre = excluded.nombre,
    url = excluded.url,
    sku_padre = excluded.sku_padre,
    precio_padre = excluded.precio_padre,
    moneda_padre = excluded.moneda_padre,
    disponible_padre = excluded.disponible_padre,
    variantes_pendientes = excluded.variantes_pendientes;
"""

GUARDAR_VARIANTE = """
INSERT INTO variantes VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (empresa_id, id_producto, id_variante) DO UPDATE SET
    opcion = excluded.opcion,
    sku = excluded.sku,
    precio = excluded.precio,
    moneda = excluded.moneda,
    disponible = excluded.disponible;
"""


def importar(conexion, productos):
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.executescript(ESQUEMA)

    with conexion:
        for producto in productos:
            clave = (producto["empresa_id"], producto["id_producto"])
            padre = producto["oferta_producto"] or {}

            conexion.execute(GUARDAR_PRODUCTO, (
                *clave, producto["plataforma"], producto["nombre"],
                producto["url"], padre.get("sku"), padre.get("precio"),
                padre.get("moneda"), padre.get("disponible"),
                producto["variantes_pendientes"],
            ))

            for variante in producto["variantes"]:
                conexion.execute(GUARDAR_VARIANTE, (
                    *clave, variante["id_variante"], variante.get("opcion"),
                    variante.get("sku"), variante.get("precio"),
                    variante.get("moneda"), variante.get("disponible"),
                ))

    total_productos = conexion.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    total_variantes = conexion.execute("SELECT COUNT(*) FROM variantes").fetchone()[0]
    return total_productos, total_variantes


def main():
    carpeta = Path(__file__).resolve().parent / "salidas"
    datos = json.loads((carpeta / "piloto_normalizado.json").read_text(encoding="utf-8"))

    with closing(sqlite3.connect(carpeta / "catalogo.sqlite3")) as conexion:
        productos, variantes = importar(conexion, datos["productos"])

    print(f"SQLite: {productos} productos y {variantes} variantes.")


if __name__ == "__main__":
    main()