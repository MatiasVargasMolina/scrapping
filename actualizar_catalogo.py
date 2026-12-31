import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path


def main():
    raiz = Path(__file__).resolve().parent
    base = raiz / "salidas" / "catalogo.sqlite3"

    if not base.is_file():
        raise SystemExit("Primero importa las capturas con importar_automatico.py.")

    with closing(sqlite3.connect(base.as_uri() + "?mode=ro", uri=True)) as conexion:
        ids = [
            str(fila[0])
            for fila in conexion.execute(
                "SELECT DISTINCT empresa_id FROM fichas_captura ORDER BY empresa_id"
            )
        ]

    if not ids:
        raise SystemExit("Todavía no hay tiendas con fichas importadas.")

    pasos = [
        ["extraer_automatico.py", "--limite", str(len(ids)), "--solo", *ids],
        ["normalizar_automatico.py"],
        ["importar_automatico.py"],
    ]

    print(f"Actualizando muestras de {len(ids)} tiendas validadas.", flush=True)
    for paso in pasos:
        subprocess.run([sys.executable, *paso], cwd=raiz, check=True)


if __name__ == "__main__":
    main()