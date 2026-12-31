import json

from catalogo.configuracion import SALIDAS
from catalogo.infraestructura.bd import conectar, inicializar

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


def guardar_captura(conexion, captura):
    """Inserta la captura y sus precios en la transacción del importador."""
    conexion.execute(
        """INSERT INTO capturas (id_captura, inicio_utc)
           VALUES (?, ?) ON CONFLICT (id_captura) DO NOTHING""",
        (captura["id_captura"], captura["inicio_utc"]),
    )
    return conexion.executemany(GUARDAR, filas_precio(captura)).rowcount


def importar_historial(conexion, captura):
    inicializar(conexion)
    with conexion:
        nuevas = guardar_captura(conexion, captura)

    total = conexion.execute(
        "SELECT COUNT(*) FROM observaciones_precio WHERE id_captura = ?",
        (captura["id_captura"],),
    ).fetchone()[0]
    return nuevas, total


def main():
    captura = json.loads(
        (SALIDAS / "piloto_normalizado.json").read_text(encoding="utf-8")
    )

    with conectar() as conexion:
        nuevas, total = importar_historial(conexion, captura)

    print(f"Captura {captura['id_captura']}: {nuevas} nuevas; {total} guardadas.")


if __name__ == "__main__":
    main()
