import json

from catalogo.configuracion import SALIDAS
from catalogo.infraestructura.archivos import leer_capturas
from catalogo.infraestructura.bd import conectar, inicializar
from catalogo.infraestructura.bd.importar_historial import guardar_captura


def importar(conexion, capturas):
    inicializar(conexion)
    nuevas_fichas = 0
    nuevos_precios = 0

    with conexion:
        for captura in capturas:
            captura_id = captura["id_captura"]
            nuevos_precios += guardar_captura(conexion, captura)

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

    return nuevas_fichas, nuevos_precios


def main():
    capturas = leer_capturas(SALIDAS)
    with conectar() as conexion:
        fichas, precios = importar(conexion, capturas)

    print(f"Fichas nuevas: {fichas}")
    print(f"Observaciones de precio nuevas: {precios}")


if __name__ == "__main__":
    main()
