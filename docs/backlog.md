# Del requisito al issue

El [backlog](../backlog/requisitos.json) registra el alcance inicial de cada requisito.
[GitHub Issues](https://github.com/MatiasVargasMolina/scrapping/issues) conserva el estado,
las decisiones, la discusión y los cambios posteriores de cada tarea.

## Añadir un requisito

1. Revisa las tareas abiertas y cerradas. Si ya existe una tarea para ese objetivo, actualízala en GitHub.
2. Para un objetivo nuevo, agrega un objeto a la lista JSON con el siguiente ID libre. Usa P0 para lo prioritario, P1 para lo siguiente y P2 para lo que puede esperar. Define criterios que se puedan comprobar. Evita adjuntar secretos o datos privados.
3. Valida el archivo y revisa el cambio en una solicitud de incorporación a `main`. Al integrarla, GitHub Actions crea los issues que faltan.

Así quedaría un nuevo objeto en la lista.

```json
{
  "id": "REQ-011",
  "prioridad": "P1",
  "titulo": "Filtrar el catálogo por tienda",
  "criterios": [
    "Al seleccionar una tienda, mostrar solo sus productos.",
    "Al seleccionar una tienda vacía, devolver una lista vacía."
  ]
}
```

Desde la raíz del repositorio en PowerShell, la primera orden valida el lote sin conectarse a GitHub. La simulación posterior consulta los issues sin modificarlos.

```powershell
python scripts/sincronizar_backlog.py --validar
$env:GITHUB_REPOSITORY = "MatiasVargasMolina/scrapping"
python scripts/sincronizar_backlog.py --simular
```

## Funcionamiento y recuperación

El [flujo](../.github/workflows/backlog.yml) requiere GitHub Actions e Issues habilitados, acceso de lectura al código y permiso de escritura sobre issues. Usa el token temporal de GitHub y ejecuta `--crear`. Para reintentar una ejecución interrumpida, abre **Actions → Sincronizar backlog → Run workflow** y selecciona `main`. Las ejecuciones del flujo se procesan de una en una.

Cada ejecución consulta las páginas de issues abiertos y cerrados. Reconoce la marca oculta `<!-- requisito:REQ-011 -->` al inicio del cuerpo o el prefijo `[REQ-011]` en el título. Conserva al menos uno y nunca recicles IDs. Los registros existentes se dejan intactos, incluso si cambias el JSON. Eliminar una entrada tampoco cierra su issue.

Una conversación por sí sola no activa GitHub Actions. El requisito tiene que quedar registrado en el archivo y llegar a `main`. Si ya se creó el issue al conversar, conserva la marca para que el flujo lo reconozca.
