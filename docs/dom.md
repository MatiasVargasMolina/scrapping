# Reutilizar una regla de extracción sobre otra página

La API recibe texto HTML de dos páginas o compara una página con una biblioteca de referencias verificadas. El primer ejemplo usa una página de filtros y lubricantes como referencia y otra de frenos como destino. La segunda añade un pie de página. El proceso calcula la afinidad, comprueba los campos de las tarjetas y guarda únicamente las extracciones aceptadas.

Para inferir selectores sin una referencia previa o corregir un precio ambiguo, consulta la [guía de revisión humana](hibrido.md).

## Probar en Windows

Abre PowerShell en la raíz del repositorio. Si ya tienes `.venv`, omite la primera línea. Instala la versión actual e inicia el servidor con una base independiente del catálogo de trabajo.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
$env:CATALOGO_DB = Join-Path $PWD "salidas/demo-dom.sqlite3"
.\.venv\Scripts\python.exe -m uvicorn catalogo.api:app --host 127.0.0.1 --port 8000
```

Deja abierta esa terminal. Abre una segunda en la misma carpeta.

```powershell
.\.venv\Scripts\python.exe ejemplos/dom/demo.py
```

La demostración envía los dos archivos de `ejemplos/dom/` al servidor local. Registra la plantilla `demo-repuestos` una vez y después consulta cada extracción guardada. La afinidad esperada es **86,66 %**. Se obtienen las pastillas PF-22 a $12.900 y el disco DF-17 a $25.990 CLP. Cada ejecución aceptada con `guardar=true` crea un nuevo registro. Para detener el servidor usa Ctrl+C en la primera terminal.

Para comparar archivos sin iniciar un servidor ni abrir SQLite, ejecuta lo siguiente.

```powershell
.\.venv\Scripts\catalogo.exe comparar_html ejemplos/dom/referencia.html ejemplos/dom/nueva.html --pesos 1 1 1 1
```

## Contrato HTTP

En [Swagger UI local](http://127.0.0.1:8000/docs) abre un endpoint, selecciona **Try it out** y modifica el ejemplo antes de pulsar **Execute**. Usa una base aparte para probar plantillas que puedan competir entre sí.

| Método y ruta | Uso |
| --- | --- |
| `POST /dom/comparar` | Envía `html_a`, `html_b` y opcionalmente `pesos`. Devuelve las cuatro métricas y la afinidad sin guardar datos. |
| `POST /dom/plantillas` | Envía un nombre único, HTML de referencia y cuatro selectores. Requiere que todas las tarjetas encontradas sean válidas. |
| `GET /dom/plantillas` | Lista los nombres y reglas disponibles. |
| `POST /dom/extraer` | Compara el HTML con todas las plantillas y prueba las más afines. El `empresa_id` es un identificador entero positivo aportado por el cliente. |
| `GET /dom/resultados/{id_resultado}` | Devuelve productos, parámetros, métricas, plantilla, empresa y fecha UTC de una extracción guardada. |

Ejemplo de registro sobre una base nueva.

```json
{
  "nombre": "fichas-v1",
  "html": "<article class='producto'><h2>Filtro</h2><i>FA-01</i><b>$6.990</b></article>",
  "reglas": {"tarjeta": ".producto", "sku": "i", "nombre": "h2", "precio": "b"}
}
```

Ejemplo de prueba de la regla sin persistir la extracción.

```json
{
  "empresa_id": 31,
  "html": "<article class='producto'><h2>Pastillas</h2><i>PF-22</i><b>$12.900</b></article>",
  "pesos": [1, 1, 1, 1],
  "umbral": 0.80,
  "margen": 0.05,
  "guardar": false
}
```

Los selectores aceptan una etiqueta o una clase simple. Cada tarjeta debe contener exactamente un elemento por campo y los campos no pueden solaparse. Los SKU deben ser únicos en la página. Se aceptan enteros CLP positivos con puntos de miles opcionales y prefijo opcional `$` o `CLP`. Se rechazan tarjetas anidadas, campos vacíos o ambiguos y precios como «Consultar». La validación detecta fallos de formato, pero no identifica de forma fiable valores semánticamente incorrectos ni tarjetas que un selector haya omitido. Revisa las primeras extracciones de cada fuente.

## Cómo se elige el extractor

1. lxml interpreta el HTML recibido y conserva el árbol de `body`. Se excluyen comentarios, `script`, `style`, `template` y `noscript`. Se ignoran texto y atributos al comparar. Los campos y clases sí se consultan al extraer.
2. El recorrido en profundidad obtiene etiquetas, relaciones y rutas. Se aplica [Jaccard con repeticiones](afinidad.md). Una cuarta métrica compara por Jaccard los pares de posición y etiqueta a partir de la primera bifurcación. La posición es la secuencia de índices de hijo desde la raíz. Intercambiar hermanos con etiquetas distintas reduce esta métrica. Un intercambio que conserve exactamente las etiquetas en cada posición es indistinguible.
3. La afinidad es una media ponderada. El orden de los pesos es etiquetas, relaciones, rutas y posición. Si ninguna página tiene bifurcaciones se omite posición. La longitud de un listado y los elementos añadidos al principio pueden bajar mucho el resultado.
4. Se prueban las referencias que cumplen simultáneamente `afinidad >= umbral` y `afinidad >= mejor - margen`. Con la configuración inicial se exige al menos 80 % y una diferencia máxima de cinco puntos porcentuales respecto al mejor resultado.
5. Una única regla válida produce `estado=extraido`. Si no hay referencias, ninguna alcanza el umbral, todas fallan o más de una funciona, se devuelve `estado=revision` y un `motivo` sin guardar productos. Tanto una revisión como una extracción corresponden a HTTP 200. Las entradas inválidas devuelven 422 y un ID de resultado inexistente devuelve 404.

Para los archivos de ejemplo, etiquetas = 10/11, relaciones = 9/10, rutas = 6/7 y posición = 8/10. Con pesos iguales la media es 0,866558. El umbral y el margen son provisionales. Para calibrarlos, clasifica páginas con y sin reglas reutilizables, reserva tiendas completas para evaluación y mide la precisión de las extracciones aceptadas y la proporción enviada a revisión. La afinidad no representa una probabilidad de acierto.

## Alcance y datos

- Es un servicio local sin autenticación. Mantén el servidor en `127.0.0.1`. Envía HTML estático en JSON. No se visitan URLs ni se ejecuta JavaScript. Una tienda con productos generados en el navegador necesita proporcionar el HTML ya renderizado.
- Por documento se admiten hasta un millón de caracteres, 5.000 elementos en el cuerpo y 80 niveles incluida la raíz. Usa muestras representativas para páginas grandes.
- SQLite guarda los árboles y reglas en `plantillas_dom`. Los resultados aceptados van a `resultados_dom` salvo que se indique `guardar=false`. El HTML original queda fuera de estas tablas. Las referencias son compartidas entre empresas y los precios extraídos se mantienen separados del historial del catálogo.
- El flujo DOM reutiliza selectores registrados. Los adaptadores de Shopify, WooCommerce y Magento conservan su flujo de consulta por plataforma.
