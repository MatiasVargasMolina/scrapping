"""Las rutas de trabajo son independientes de dónde se instala el paquete."""
import os
from pathlib import Path

RAIZ = Path(os.environ.get("CATALOGO_RAIZ") or Path.cwd()).expanduser().resolve()
EMPRESAS = RAIZ / "data" / "empresas.json"
SALIDAS = RAIZ / "salidas"
