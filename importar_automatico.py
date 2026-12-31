import json
import sqlite3
from contextlib import closing
from pathlib import Path

from importar_historial import ESQUEMA, GUARDAR, filas_precio


def importar(conexion, capturas):
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.executescript(ESQUEMA + """
        CREATE TABLE IF NOT EXISTS fichas_captura (
            id_captura TEXT NOT NULL REFERENCES capturas (id_captura),
            empresa_id INTEGER NOT NULL,
            id_producto TEXT NOT NULL,
            plataforma TEXT NOT NULL,
            ficha_json TEXT NOT NULL,
            PRIMARY KEY (id_captura, empresa_id, id_producto)
        );
    """)

    nuevas_fichas = 0
    nuevos_precios = 0

    with conexion:
        for captura in capturas:
            captura_id = captura["id_captura"]
            conexion.execute(
                """INSERT INTO capturas (id_captura, inicio_utc)
                   VALUES (?, ?) ON CONFLICT (id_captura) DO NOTHING""",
                (captura_id, captura["inicio_utc"]),
            )

            fichas = (
                (captura_id, ficha["empresa_id"], ficha["id_producto"],
                 ficha["plataforma"], json.dumps(ficha, ensure_ascii=False))
                for ficha in captura["productos"]
            )
            nuevas_fichas += conexion.executemany(
                """INSERT INTO fichas_captura
                   (id_captura, empresa_id, id_producto, plataforma, ficha_json)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT (id_captura, empresa_id, id_producto) DO NOTHING""",
                fichas,
            ).rowcount
            nuevos_precios += conexion.executemany(
                GUARDAR, filas_precio(captura)
            ).rowcount

    return nuevas_fichas, nuevos_precios


def main():
    carpeta = Path(__file__).resolve().parent / "salidas"
    datos = json.loads(
        (carpeta / "capturas_automaticas.json").read_text(encoding="utf-8")
    )

    with closing(sqlite3.connect(carpeta / "catalogo.sqlite3")) as conexion:
        fichas, precios = importar(conexion, datos["capturas"])

    print(f"Fichas nuevas: {fichas}")
    print(f"Observaciones de precio nuevas: {precios}")


if __name__ == "__main__":
    main()
