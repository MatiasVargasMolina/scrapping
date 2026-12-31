import json
from collections import Counter
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from catalogo.configuracion import EMPRESAS, SALIDAS
from catalogo.dominio.detector import detectar_tecnologia
from catalogo.infraestructura.http import descargar
from catalogo.infraestructura.robots import permite_lectura

CLASES_ELEGIBLES = {
    "Compra web y precios",
    "Precios, sin compra web verificada",
}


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


def ejecutar(limite=5, pausar=()):
    datos = json.loads(EMPRESAS.read_text(encoding="utf-8"))
    reporte = diagnosticar(datos["empresas"], limite, set(pausar))
    resumen = dict(Counter(fila["estado"] for fila in reporte))

    salida = SALIDAS / "diagnostico_fuentes.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(
        json.dumps({"resumen": resumen, "tiendas": reporte}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"{len(reporte)} tiendas registradas.")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(f"Reporte: {salida}")
