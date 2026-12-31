# Catálogo local en SQLite

Los importadores, la verificación y la consulta de tiendas comparten la misma base.
La ruta predeterminada es `salidas/catalogo.sqlite3`. Para probar una base
independiente en PowerShell, activa el entorno del proyecto y ejecuta desde su raíz
los siguientes comandos.

```powershell
$env:CATALOGO_DB = Join-Path $PWD "salidas/prueba.sqlite3"
catalogo iniciar_bd
catalogo importar_automatico
catalogo importar_automatico
catalogo iniciar_bd
```

El ejemplo usa `salidas/capturas_automaticas.json` y los avances de paginación
`salidas/avance_woo_*.json` de todas las tiendas. Si los datos se mantienen, la
segunda importación debe indicar cero fichas y precios nuevos. Para volver a la
ruta predeterminada ejecuta `Remove-Item Env:CATALOGO_DB`. La variable solo
cambia la ubicación de SQLite. La carpeta de entrada de los JSON se mantiene.

## Qué se guarda

| Comando | Entrada en `salidas/` | Efecto |
| --- | --- | --- |
| `iniciar_bd` | Ninguna | Crea las tablas que falten, ejecuta `quick_check` y `foreign_key_check` e informa el total de capturas. |
| `importar_automatico` | `capturas_automaticas.json` y `avance_woo_*.json` | Agrega capturas, fichas completas en JSON y observaciones de precio. |
| `importar_sqlite` | `piloto_normalizado.json` | Inserta o actualiza productos y variantes del piloto. |
| `importar_historial` | `piloto_normalizado.json` | Agrega capturas y precios del piloto al historial. |

Las capturas conservan el primer valor registrado para cada clave. Una nueva
observación de la misma oferta requiere otro `id_captura`. Cuando existen
variantes se importan sus precios. Para una oferta de producto se exige que
no queden variantes pendientes. Solo se registran importes con moneda.

El comando de actualización obtiene los identificadores de tienda de
`fichas_captura` en modo de solo lectura. Ejecuta `catalogo importar_automatico`
al menos una vez con capturas válidas para contar con tiendas actualizables.

## Integridad y compatibilidad

- Se usa el esquema SQLite original. Los importadores crean automáticamente
  las tablas ausentes. Las columnas existentes se mantienen, por lo que un
  cambio de formato futuro requerirá una migración.
- Cada conexión activa las claves foráneas y se cierra al terminar.
  Cada importador maneja su propia transacción de datos. Si una fila falla,
  se revierte todo el lote de esa ejecución. Las tablas creadas se conservan.
- Para trabajar sobre un catálogo previo, haz una copia de seguridad con
  las conexiones cerradas. Conserva el archivo fuera del control de versiones.
