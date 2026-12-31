"""API local para comparar HTML y reutilizar extractores de catálogos."""

from importlib.resources import files
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from catalogo.aplicacion import adaptativo, hibrido
from catalogo.dominio.dom import MAX_CARACTERES
from catalogo.infraestructura.bd import plantillas

app = FastAPI(title="Catálogo de repuestos · Afinidad DOM", version="0.4.0")

HTML = Annotated[str, Field(min_length=1, max_length=MAX_CARACTERES)]
Selector = Annotated[str, Field(min_length=1, max_length=100)]
Peso = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Proporcion = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Reglas(Entrada):
    tarjeta: Selector
    sku: Selector
    nombre: Selector
    precio: Selector


_EJEMPLO_A = "<article><h2>Filtro</h2><i>FA-01</i><b>$6.990</b></article>"
_EJEMPLO_B = "<article><h2>Pastillas</h2><i>PF-22</i><b>$12.900</b></article>"


class Referencia(Entrada):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "nombre": "muestra",
                    "html": _EJEMPLO_A,
                    "reglas": {
                        "tarjeta": "article",
                        "sku": "i",
                        "nombre": "h2",
                        "precio": "b",
                    },
                }
            ]
        }
    )
    nombre: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
    html: HTML
    reglas: Reglas


class Ponderacion(Entrada):
    pesos: tuple[Peso, Peso, Peso, Peso] = Field(
        default=(1, 1, 1, 1),
        description="Etiquetas, relaciones, rutas y orden de los elementos.",
    )

    @model_validator(mode="after")
    def comprobar_pesos(self):
        if not any(self.pesos):
            raise ValueError("Usa al menos un peso positivo.")
        return self


class Comparacion(Ponderacion):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"html_a": _EJEMPLO_A, "html_b": _EJEMPLO_B, "pesos": [1, 1, 1, 1]}
            ]
        }
    )
    html_a: HTML
    html_b: HTML


class Opciones(Ponderacion):
    html: HTML
    empresa_id: int = Field(strict=True, gt=0, le=2**63 - 1)
    umbral: Proporcion = 0.80
    margen: Proporcion = 0.05


class Consulta(Opciones):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "html": _EJEMPLO_B,
                    "empresa_id": 31,
                    "umbral": 0.8,
                    "margen": 0.05,
                    "guardar": False,
                    "pesos": [1, 1, 1, 1],
                }
            ]
        }
    )
    guardar: bool = Field(default=True, strict=True)


class Hibrido(Opciones):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "empresa_id": 31,
                    "modo": "revisar",
                    "html": (
                        "<article><h2>Filtro</h2><i class='sku'>FA-01</i><b>$6.990</b></article>"
                        "<article><h2>Pastillas</h2><i class='sku'>PF-22</i><b>$12.900</b></article>"
                    ),
                }
            ]
        }
    )
    modo: Literal["auto", "revisar"] = "auto"


class Documento(Entrada):
    html: HTML


class Correccion(Documento):
    reglas: Reglas


@app.exception_handler(RequestValidationError)
async def entrada_invalida(request: Request, error: RequestValidationError):
    # El HTML puede contener información privada. Evita reproducirlo en errores.
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"campo": list(e["loc"]), "mensaje": e["msg"]} for e in error.errors()
            ]
        },
    )


@app.exception_handler(ValueError)
async def datos_invalidos(request: Request, error: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.post("/dom/comparar")
def comparar(datos: Comparacion):
    """Comparar dos documentos sin guardar datos."""
    return adaptativo.comparar_html(**datos.model_dump())


@app.post("/dom/plantillas", status_code=201)
def registrar(datos: Referencia):
    """Comprobar los selectores sobre la muestra y registrar su árbol."""
    return adaptativo.registrar(**datos.model_dump())


@app.get("/dom/plantillas")
def listar():
    """Listar plantillas y reglas disponibles."""
    return [
        {"nombre": p["nombre"], "reglas": p["reglas"]}
        for p in plantillas.listar_plantillas()
    ]


@app.post("/dom/extraer")
def extraer(datos: Consulta):
    """Extraer con una única regla válida o explicar por qué se requiere revisión."""
    return adaptativo.extraer(**datos.model_dump())


@app.get("/dom/resultados/{id_resultado}")
def resultado(id_resultado: int):
    """Consultar una extracción guardada."""
    if not 0 < id_resultado <= 2**63 - 1:
        raise HTTPException(422, "ID fuera de rango.")
    registro = plantillas.consultar_resultado(id_resultado)
    if registro is None:
        raise HTTPException(404, "Resultado inexistente.")
    return registro


@app.get("/revision", response_class=HTMLResponse, include_in_schema=False)
def revision():
    """Interfaz para inspeccionar y aprobar la propuesta sin ejecutar el HTML recibido."""
    return HTMLResponse(
        files("catalogo").joinpath("revision.html").read_text(encoding="utf-8"),
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; connect-src 'self'; img-src data:; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
            "Cache-Control": "no-store",
        },
    )


@app.post("/dom/hibrido")
def analizar(datos: Hibrido):
    """Reutilizar una plantilla, generar una regla clara o remitir la decisión a revisión."""
    return hibrido.analizar(**datos.model_dump())


@app.post("/dom/revisiones/{id_revision}/retomar")
def retomar(id_revision: int, datos: Documento):
    """Recuperar la propuesta con el mismo HTML que originó la revisión."""
    return hibrido.retomar(id_revision, datos.html)


@app.post("/dom/revisiones/{id_revision}/validar")
def validar(id_revision: int, datos: Correccion):
    """Probar selectores editados sin registrar una plantilla ni guardar productos."""
    return hibrido.validar(id_revision, **datos.model_dump())


@app.post("/dom/revisiones/{id_revision}/aprobar")
def aprobar(id_revision: int, datos: Referencia):
    """Volver a validar y guardar en una transacción la plantilla y la extracción."""
    return hibrido.aprobar(id_revision, **datos.model_dump())


@app.post("/dom/revisiones/{id_revision}/descartar")
def descartar(id_revision: int):
    """Cerrar una revisión sin incorporar la plantilla ni los productos."""
    plantillas.descartar_revision(id_revision)
    return {"estado": "descartada"}
