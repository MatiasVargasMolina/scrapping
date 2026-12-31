"""Actualiza las empresas con fichas importadas, en orden y en un solo proceso."""
from catalogo.aplicacion import extraer_automatico, normalizar_automatico
from catalogo.infraestructura.bd import empresas_con_fichas, importar_automatico


def main():
    ids = empresas_con_fichas()
    if not ids:
        raise SystemExit("Primero ejecuta catalogo importar_automatico con fichas válidas.")

    print(f"Actualizando muestras de {len(ids)} tiendas validadas.", flush=True)
    extraer_automatico.ejecutar(limite=len(ids), solo=ids)
    normalizar_automatico.main()
    importar_automatico.main()
