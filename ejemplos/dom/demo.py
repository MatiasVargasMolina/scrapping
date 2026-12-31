"""Demostración local. Inicia antes el servidor siguiendo docs/dom.md."""

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CARPETA = Path(__file__).resolve().parent


def solicitar(ruta, datos=None):
    cuerpo = None if datos is None else json.dumps(datos).encode("utf-8")
    peticion = Request(
        "http://127.0.0.1:8000/dom/" + ruta,
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(peticion, timeout=15) as respuesta:
            return json.load(respuesta)
    except HTTPError as error:
        raise SystemExit(error.read().decode("utf-8")) from error
    except URLError as error:
        raise SystemExit(
            "Comprueba que el servidor esté activo en 127.0.0.1:8000."
        ) from error


def main():
    referencia = (CARPETA / "referencia.html").read_text(encoding="utf-8")
    nueva = (CARPETA / "nueva.html").read_text(encoding="utf-8")
    comparacion = solicitar("comparar", {"html_a": referencia, "html_b": nueva})
    print(f"Afinidad DOM: {comparacion['afinidad']:.2%}")
    if "demo-repuestos" not in {p["nombre"] for p in solicitar("plantillas")}:
        solicitar(
            "plantillas",
            {
                "nombre": "demo-repuestos",
                "html": referencia,
                "reglas": {
                    "tarjeta": ".producto",
                    "sku": ".sku",
                    "nombre": "h2",
                    "precio": ".precio",
                },
            },
        )
    lote = solicitar("extraer", {"empresa_id": 31, "html": nueva, "guardar": True})
    if lote["estado"] != "extraido":
        raise SystemExit(json.dumps(lote, indent=2, ensure_ascii=False))
    registro = solicitar(f"resultados/{lote['id_resultado']}")
    print(json.dumps(registro, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
