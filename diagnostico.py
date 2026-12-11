import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from detector import detectar_tecnologia


def main():
    ruta = Path(__file__).resolve().parent / "data" / "empresas.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    empresa = next(e for e in datos["empresas"] if e["id"] == 13)

    solicitud = Request(
        empresa["url"],
        headers={"User-Agent": "CatalogoRepuestos/0.1"},
    )

    try:
        with urlopen(solicitud, timeout=15) as respuesta:
            url_final = respuesta.geturl()
            charset = respuesta.headers.get_content_charset() or "utf-8"
            html = respuesta.read().decode(charset, errors="replace")
    except (URLError, TimeoutError) as error:
        print(f"No se pudo leer la tienda: {error}")
        return

    plataforma, senales = detectar_tecnologia(html)
    print(f"Tienda: {empresa['nombre']}")
    print(f"URL final: {url_final}")
    print(f"Plataforma probable: {plataforma}")
    print(f"Señales: {', '.join(senales) or 'ninguna'}")


if __name__ == "__main__":
    main()