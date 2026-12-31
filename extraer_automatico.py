import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from uuid import uuid4

from diagnosticar_fuentes import permite_lectura
from extraer_magento import extraer_lote as leer_magento
from extraer_shopify import descargar, extraer_producto
from listar_coleccion_shopify import listar_fichas_coleccion
from paginar_woocommerce import extraer_muestra_woo
from plan_extraccion import COLECCIONES, PILOTO


def comprobar_permiso(url):
    if not permite_lectura(url):
        raise PermissionError(f"Ruta no permitida por robots.txt: {url}")


def probar_tienda(tienda):
    empresa_id = tienda["empresa_id"]
    plataforma = tienda["plataforma"]
    partes = urlsplit(tienda["url_original"])
    origen = f"{partes.scheme}://{partes.netloc}"
    base = PILOTO.get(empresa_id, (plataforma, origen))[1].rstrip("/")

    if plataforma == "woocommerce":
        return extraer_muestra_woo(
            base, comprobar_permiso, max_paginas=2, por_pagina=3
        )

    if plataforma == "shopify":
        ruta = COLECCIONES.get(empresa_id) or f"{base}/search?q=Toyota&type=product"
        comprobar_permiso(ruta)
        fichas = listar_fichas_coleccion(ruta)[:3]

        if not fichas:
            return {"metodo": "Shopify", "fuente": ruta, "productos": []}

        comprobar_permiso(f"{base}/cart.js")
        moneda = json.loads(descargar(f"{base}/cart.js")).get("currency")
        if moneda != "CLP":
            raise ValueError(f"El extractor piloto exige CLP; moneda recibida: {moneda}")

        productos = []
        for ficha in fichas:
            sleep(1)
            comprobar_permiso(ficha.rstrip("/") + ".js")
            productos.append(extraer_producto(ficha))

        return {
            "metodo": "Shopify Product AJAX",
            "fuente": ruta,
            "alcance": "muestra de colección o búsqueda, no catálogo completo",
            "productos": productos,
        }

    if plataforma == "magento":
        ruta = f"{base}/graphql"
        comprobar_permiso(ruta)
        respuesta = leer_magento(base, busqueda="Toyota")
        return {
            "metodo": "Magento GraphQL",
            "fuente": ruta,
            "alcance": "búsqueda Toyota, primera página",
            "productos": respuesta["items"][:3],
        }

    raise ValueError(f"No hay adaptador para {plataforma}")


def misma_fuente(tienda, previa):
    return (
        previa is not None
        and previa.get("url_original") == tienda.get("url_original")
        and previa.get("plataforma") == tienda.get("plataforma")
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limite", type=int, default=3)
    parser.add_argument("--reanudar", action="store_true")
    parser.add_argument("--solo", type=int, nargs="+", metavar="ID")
    args = parser.parse_args()

    if args.limite < 1:
        parser.error("--limite debe ser mayor que cero")

    carpeta = Path(__file__).resolve().parent / "salidas"
    diagnostico = json.loads(
        (carpeta / "diagnostico_fuentes.json").read_text(encoding="utf-8")
    )
    tiendas = diagnostico["tiendas"]
    seleccion = set(args.solo or [])
    ids_conocidos = {tienda["empresa_id"] for tienda in tiendas}

    if seleccion - ids_conocidos:
        parser.error(f"IDs no encontrados: {sorted(seleccion - ids_conocidos)}")

    salida = carpeta / "extraccion_automatica.json"
    previas = {}

    if (args.reanudar or seleccion) and salida.exists():
        anterior = json.loads(salida.read_text(encoding="utf-8"))
        previas = {fila["empresa_id"]: fila for fila in anterior["tiendas"]}

    pausados = {
        urlsplit(fila["url_original"]).hostname
        for fila in previas.values()
        if fila["estado"] == "limitada_429" and fila.get("url_original")
    }

    resultados = []
    intentadas = 0

    for tienda in tiendas:
        empresa_id = tienda["empresa_id"]
        previa = previas.get(empresa_id)
        reutilizable = misma_fuente(tienda, previa)
        fila = {**tienda, "estado_diagnostico": tienda["estado"]}
        dominio = urlsplit(tienda.get("url_original") or "").hostname

        if tienda["estado"] != "plataforma_detectada":
            fila["estado"] = "no_consultada"

        elif seleccion and empresa_id not in seleccion:
            if reutilizable:
                resultados.append(previa)
                continue
            fila["estado"] = "pendiente_por_limite"

        elif (
            args.reanudar
            and not seleccion
            and reutilizable
            and previa["estado"] not in {"pendiente_por_limite", "no_consultada"}
        ):
            resultados.append(previa)
            continue

        elif dominio in pausados:
            if reutilizable and previa["estado"] == "limitada_429":
                resultados.append(previa)
                continue
            fila["estado"] = "pausada_por_429"

        elif intentadas >= args.limite:
            if reutilizable:
                resultados.append(previa)
                continue
            fila["estado"] = "pendiente_por_limite"

        else:
            if intentadas:
                sleep(2)
            intentadas += 1

            try:
                inicio_utc = datetime.now(timezone.utc).isoformat()
                lote = probar_tienda(tienda)
                fila.update(lote)

                if lote["productos"]:
                    fila.update(
                        estado="ok",
                        id_captura=str(uuid4()),
                        inicio_utc=inicio_utc,
                    )
                else:
                    fila["estado"] = "sin_resultados"

            except HTTPError as error:
                fila.update(
                    estado="error_http", http=error.code, url_error=error.geturl()
                )
                if error.code == 429:
                    pausados.add(dominio)
                    fila.update(
                        estado="limitada_429",
                        retry_after=error.headers.get("Retry-After"),
                    )

            except PermissionError as error:
                fila.update(estado="no_permitida_por_robots", detalle=str(error))

            except (URLError, TimeoutError, ValueError) as error:
                fila.update(estado="ruta_no_verificada", detalle=str(error))

            print(f"{tienda['nombre']}: {fila['estado']}")
            if fila.get("id_captura"):
                print(f"  Captura: {fila['id_captura']}")
            if "paginas_leidas" in fila:
                print(f"  Páginas leídas: {fila['paginas_leidas']}")
            if "productos" in fila:
                print(f"  Fichas: {len(fila['productos'])}")

        resultados.append(fila)

    resumen = dict(Counter(fila["estado"] for fila in resultados))
    temporal = salida.with_suffix(".tmp")
    temporal.write_text(
        json.dumps(
            {"resumen": resumen, "tiendas": resultados},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    temporal.replace(salida)

    print(f"Tiendas intentadas en esta ejecución: {intentadas}")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(f"Reporte: {salida}")


if __name__ == "__main__":
    main()