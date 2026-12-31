import argparse
import json
from collections import Counter
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from detector import detectar_tecnologia
from extraer_shopify import descargar


CLASES_ELEGIBLES = {
    "Compra web y precios",
    "Precios, sin compra web verificada",
}
AGENTE = "CatalogoRepuestos/0.1"


def permite_lectura(url):
    try:
        texto = descargar(urljoin(url, "/robots.txt")).decode(
            "utf-8", errors="replace"
        )
    except HTTPError as error:
        if error.code == 404:
            return True
        raise

    reglas = RobotFileParser()
    reglas.parse(texto.splitlines())
    return reglas.can_fetch(AGENTE, url)


def diagnosticar(empresas, limite, pausadas):
    reporte = []
    dominios_pausados = set()
    intentadas = 0

    for empresa in empresas:
        url = empresa.get("url")
        partes = urlsplit(url or "")
        dominio = partes.hostname
        fila = {
            "empresa_id": empresa["id"],
            "nombre": empresa["nombre"],
            "url_original": url,
            "clasificacion": empresa.get("clasificacion"),
        }

        if not dominio or partes.scheme not in {"http", "https"}:
            fila["estado"] = "sin_url_web"
        elif (
            empresa.get("clasificacion") not in CLASES_ELEGIBLES
            or empresa.get("precio_publico") != "Sí"
        ):
            fila["estado"] = "fuera_del_alcance_del_catalogo"
        elif empresa["id"] in pausadas or dominio in dominios_pausados:
            fila["estado"] = "pausada"
        elif intentadas >= limite:
            fila["estado"] = "pendiente_por_limite"
        else:
            if intentadas:
                sleep(2)
            intentadas += 1

            try:
                if not permite_lectura(url):
                    fila["estado"] = "no_permitida_por_robots"
                else:
                    html = descargar(url).decode("utf-8", errors="replace")
                    plataforma, senales = detectar_tecnologia(html)
                    fila.update(
                        estado="plataforma_detectada" if senales and plataforma != "desconocida"
                        else "plataforma_no_confirmada",
                        plataforma=plataforma,
                        senales=senales,
                    )
            except HTTPError as error:
                fila["http"] = error.code
                fila["estado"] = "error_http"
                if error.code == 429:
                    fila["estado"] = "limitada_429"
                    fila["retry_after"] = error.headers.get("Retry-After")
                    dominios_pausados.add(dominio)
            except (URLError, TimeoutError) as error:
                fila.update(estado="error_conexion", detalle=str(error))

        reporte.append(fila)

    return reporte


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limite", type=int, default=5)
    parser.add_argument("--pausar", type=int, nargs="*", default=[])
    args = parser.parse_args()

    if args.limite < 1:
        parser.error("--limite debe ser mayor que cero")

    raiz = Path(__file__).resolve().parent
    datos = json.loads((raiz / "data" / "empresas.json").read_text(encoding="utf-8"))
    reporte = diagnosticar(datos["empresas"], args.limite, set(args.pausar))
    resumen = dict(Counter(fila["estado"] for fila in reporte))

    salida = raiz / "salidas" / "diagnostico_fuentes.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(
        json.dumps({"resumen": resumen, "tiendas": reporte}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"{len(reporte)} tiendas registradas.")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(f"Reporte: {salida}")


if __name__ == "__main__":
    main()