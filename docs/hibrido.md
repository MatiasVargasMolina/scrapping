# Extracción híbrida con revisión humana

La API combina plantillas conocidas y selectores inferidos desde el HTML. En modo híbrido guarda las extracciones claras y entrega un enlace de revisión cuando encuentra dudas. Para inspeccionar cada decisión, la pantalla permite forzar la aprobación manual.

## Probar en PowerShell

Desde la raíz del repositorio, usa el entorno virtual del proyecto. Para crear uno nuevo ejecuta primero `py -3 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
$env:CATALOGO_DB = Join-Path $PWD "salidas/demo-hibrido.sqlite3"
.\.venv\Scripts\python.exe -m uvicorn catalogo.api:app --host 127.0.0.1 --port 8000
```

Abre [Revisión de productos](http://127.0.0.1:8000/revision). El servidor está pensado para uso local y carece de autenticación. Si ya hay un servidor en ese puerto, detenlo con Ctrl+C antes de iniciar el nuevo.

1. Pulsa **Cargar ejemplo** y activa **Guardar automáticamente los casos claros y revisar solo las dudas**. Pulsa **Procesar en modo híbrido**. En una base nueva, los dos precios por producto requieren revisión.
2. Compara los importes del HTML con la tabla. Prueba el selector de precio `.anterior` y pulsa **Validar selectores**. Verás $19.990 y $29.990. Cambia a `.precio` y vuelve a validar. Deben aparecer $12.900 y $25.990. Cada edición deshabilita la aprobación hasta volver a validar.
3. Revisa el nombre de la plantilla y pulsa **Aprobar y guardar**. Para terminar sin registrar una plantilla ni guardar productos puedes elegir **Descartar revisión**.
4. Si aprobaste, selecciona **Nueva revisión**. Repite el primer paso con la misma empresa. El modo híbrido reutilizará la decisión después de comprobar que los campos siguen siendo válidos. La casilla se desmarca al iniciar una nueva revisión para permitir una prueba sin guardado automático.

Para probar un caso claro desde cero, abre el archivo `ejemplos/dom/nueva.html`, indica un ID de empresa positivo y activa el modo híbrido. La demostración usa documentos locales. El servidor recibe el contenido del HTML y no realiza solicitudes a tiendas.

## Contrato de la API

En otra terminal PowerShell puedes enviar un documento sin indicar selectores.

```powershell
$servidor = "http://127.0.0.1:8000"
$datos = @{
    html = Get-Content -Raw -Encoding UTF8 ejemplos/dom/nueva.html
    empresa_id = 31
    modo = "auto"
} | ConvertTo-Json
$respuesta = Invoke-RestMethod -Method Post -Uri "$servidor/dom/hibrido" -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($datos))
$respuesta | ConvertTo-Json -Depth 8
```

El modo `auto` es el predeterminado de la API. Con `modo="revisar"` se genera una propuesta para aprobación manual incluso si hay una única regla clara. Las opciones `pesos`, `umbral` y `margen` controlan la [comparación con referencias](dom.md). La confianza de una regla inferida se decide mediante las comprobaciones que siguen, independientemente de la puntuación de afinidad.

- `estado="extraido"` indica que se guardaron productos. `origen` distingue una propuesta nueva de una plantilla reutilizada. Consulta `GET /dom/resultados/{id_resultado}`.
- `estado="revision"` devuelve un ID, motivos, los selectores disponibles y una vista previa cuando la regla es válida. Los productos de la vista previa aún no están guardados. Abre la ruta de `url_revision` en el mismo servidor y vuelve a cargar el HTML original.
- `POST /dom/extraer` conserva su comportamiento anterior para clientes que solo quieren aplicar plantillas existentes.

Las siguientes rutas usan el prefijo `/dom/revisiones/{id_revision}`.

| Método | Cuerpo JSON | Operación |
| --- | --- | --- |
| `POST /retomar` | `html` | Verificar la huella y reconstruir la propuesta inicial. |
| `POST /validar` | `html`, `reglas` | Ver la extracción con los selectores editados. |
| `POST /aprobar` | `html`, `reglas`, `nombre` | Revalidar, registrar la plantilla y guardar los productos en una sola transacción. |
| `POST /descartar` | Sin cuerpo | Cerrar la revisión sin guardar productos. |

Los campos de `reglas` son `tarjeta`, `sku`, `nombre` y `precio`. Cada selector es una etiqueta o clase simple. Si corriges una regla y el nombre ya se utiliza para otra definición, elige un nombre nuevo. El servidor rechaza los cambios de documento, las reglas inválidas y los intentos de resolver dos veces una misma revisión.

## Criterios de decisión

El detector recorre el DOM desde las hojas hacia la raíz y agrupa ramas hermanas que contienen señales de varios campos. Elige el grupo más numeroso. Busca selectores comunes que cubran exactamente las tarjetas y seleccionen una vez cada campo en cada tarjeta. Usa clases y atributos `itemprop`, títulos de HTML, marcas de moneda y patrones de SKU. Valida el lote íntegro con el extractor de productos.

- Para crear una regla automáticamente se exigen al menos dos tarjetas hermanas, un solo listado, evidencias claras de los tres campos, SKU únicos y precios enteros positivos en CLP. Si hay precios alternativos, datos faltantes o varios grupos posibles se solicita revisión.
- Una plantilla cercana que compite con otra, falla o difiere de la propuesta clara también se remite a revisión. Una decisión humana previa tiene prioridad para la misma empresa y distribución de etiquetas, clases y atributos `itemprop`. El servidor vuelve a comprobar la regla sobre los datos nuevos.
- La heurística puede omitir productos con otra estructura o interpretar incorrectamente un campo. Comprueba las primeras extracciones de cada tienda antes de confiar en su automatización. Las páginas con contenido dinámico requieren el HTML ya renderizado.

## Persistencia

Las revisiones pendientes conservan el identificador, la empresa, la huella SHA-256 del texto, el estado y, cuando procede, un motivo de revisión. El HTML y los cambios aún sin aprobar se mantienen fuera de SQLite. Conserva el documento original, incluidos los saltos de línea, para retomar el caso. Una aprobación registra además el nombre de la plantilla y una huella de la distribución de campos. Los resultados se guardan en `resultados_dom`, separados del historial del catálogo. Cada solicitud aceptada crea una nueva extracción.
