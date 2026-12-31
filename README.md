# Catálogo de repuestos

Herramienta de Python para detectar tiendas, extraer muestras de Shopify, WooCommerce y Magento, guardar precios en SQLite y comparar jerarquías de etiquetas. La [API DOM](docs/dom.md) permite reutilizar reglas sobre HTML estático. La [configuración de consultas en línea por tienda](https://github.com/MatiasVargasMolina/scrapping/issues/5) sigue en el backlog.

## Primer uso en Windows

Usa Python 3.10 o superior. Abre PowerShell en la raíz del proyecto. Estos comandos usan el ejecutable del entorno virtual directamente y funcionan sin activar scripts de PowerShell.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\catalogo.exe --help
.\.venv\Scripts\catalogo.exe afinidad ejemplos/a.json ejemplos/b.json
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

En Linux y macOS usa `python3 -m venv .venv`, `source .venv/bin/activate` y `python -m pip install -e '.[test]'`. La instalación incluye lxml para el HTML, FastAPI, Pydantic y Uvicorn para la API y HTTPX para las pruebas.

En los ejemplos siguientes, `catalogo` equivale a `.\.venv\Scripts\catalogo.exe` en Windows o `python -m catalogo` con el entorno activo.

## Proponer selectores y revisar productos

El [modo híbrido](docs/hibrido.md) descubre tarjetas repetidas y propone selectores de SKU, nombre y precio. Se puede revisar el lote en [la interfaz local](http://127.0.0.1:8000/revision) y corregir los selectores antes de guardarlos. Activa el guardado automático para revisar solo los casos dudosos.

```powershell
$env:CATALOGO_DB = Join-Path $PWD "salidas/demo-hibrido.sqlite3"
.\.venv\Scripts\python.exe -m uvicorn catalogo.api:app --host 127.0.0.1 --port 8000
```

## Comparar dos páginas HTML

```powershell
.\.venv\Scripts\catalogo.exe comparar_html ejemplos/dom/referencia.html ejemplos/dom/nueva.html
```

Para probar la selección automática del extractor, consulta la [demostración de la API](docs/dom.md). Se incluyen dos documentos de ejemplo, reglas de extracción y una prueba de lectura del resultado desde SQLite.

## Cargar muestras sin consultar tiendas

Una base de prueba permite explorar los datos sin cambiar el catálogo habitual. Si ya usaste el nombre de archivo de ejemplo, elige otro para empezar en blanco.

```powershell
$env:CATALOGO_DB = Join-Path $PWD "salidas/prueba.sqlite3"
catalogo iniciar_bd
catalogo importar_automatico
catalogo importar_sqlite
catalogo importar_historial
catalogo iniciar_bd
Remove-Item Env:CATALOGO_DB
```

Con los datos incluidos se obtienen 14 capturas, 65 fichas automáticas y 77 observaciones de precio (61 automáticas y 16 del piloto). El piloto también carga 15 productos y 7 variantes en sus tablas. Repetir el lote conserva los conteos. Consulta la [guía de SQLite](docs/bd.md) para ver las tablas, claves y transacciones.

## Arquitectura

El paquete sigue una arquitectura por capas en un único proyecto instalable con estructura `src/`. La interfaz procesa argumentos, la aplicación coordina las operaciones y la infraestructura se ocupa de los servicios externos. El dominio puede probarse sin abrir archivos, conexiones ni sockets.

```text
src/catalogo/
├── api.py                    # Endpoints de comparación y extracción DOM
├── cli.py                    # Comandos y validación de argumentos
├── configuracion.py          # Rutas de trabajo
├── dominio/                  # Afinidad, detección, planificación y normalización
├── aplicacion/               # Flujos de diagnóstico, extracción y actualización
└── infraestructura/
    ├── bd/                   # Conexión, esquema SQLite e importadores
    ├── tiendas/              # Adaptadores para cada plataforma
    ├── archivos.py           # Lectura de capturas y avances
    ├── robots.py             # Consulta de reglas de acceso
    └── http.py               # Descargas HTTP
tests/                        # Pruebas sin acceso a tiendas
ejemplos/                     # Árboles JSON para comparar
data/                         # Registro de empresas
salidas/                      # Muestras, reportes y base de trabajo
backlog/                      # Requisitos y criterios de aceptación
scripts/                      # Sincronización de issues
```

Por defecto se buscan `data/` y `salidas/` en el directorio actual. Para trabajar desde otra ubicación define `CATALOGO_RAIZ` con la ruta absoluta de la carpeta que contiene ambos directorios. La variable `CATALOGO_DB` tiene prioridad para SQLite. Las muestras ya versionadas en `salidas/` siguen bajo el control de Git. Se ignoran nuevas salidas. Para evitar modificar las muestras, trabaja con copias de ambas carpetas en otra raíz.

## Migrar los comandos

Sustituye `python nombre.py` por `catalogo nombre`. Por ejemplo, `python extraer_automatico.py --limite 2` pasa a ser `catalogo extraer_automatico --limite 2`. Consulta los argumentos con `catalogo nombre --help`.

| Flujo | Comandos en orden |
| --- | --- |
| Muestra automática | `diagnosticar_fuentes` → `extraer_automatico` → `normalizar_automatico` → `importar_automatico` |
| Paginación de una tienda validada | `continuar_woocommerce --solo 66 --paginas 1` → `importar_automatico` |
| Actualizar tiendas con fichas en SQLite | `actualizar_catalogo` ejecuta extracción, normalización e importación |
| Piloto | `plan_extraccion` → `ejecutar_piloto` → `normalizar_piloto` → `importar_sqlite` → `importar_historial` |
| Revisar muestras en Excel | `exportar_excel` genera `salidas/revision_catalogo.csv` desde los JSON |
| Herramientas individuales | `diagnostico`, `extraer_magento`, `extraer_shopify`, `listar_coleccion_shopify`, `extraer_woocommerce` |

El diagnóstico, la extracción, la paginación y la actualización hacen solicitudes reales. Comprueba permisos y límites antes de usarlos. El flujo automático consulta `robots.txt` y pausa dominios ante HTTP 429. Los comandos individuales y el piloto conservan sus restricciones originales. La búsqueda automática emplea todavía la muestra Toyota.

## Comparar árboles y proponer requisitos

- [Afinidad de árboles](docs/afinidad.md) explica las tres métricas, los pesos y la calibración con ejemplos. El resultado del ejemplo es 0,5 con pesos iguales.
- [Backlog](docs/backlog.md) explica cómo registrar requisitos en `backlog/requisitos.json`. El flujo crea los [issues](https://github.com/MatiasVargasMolina/scrapping/issues) que faltan al integrar cambios en `main`.
