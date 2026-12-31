# Catálogo de repuestos

## Requisitos y seguimiento

- Antes de implementar un requisito nuevo solicitado por el usuario, revisa `backlog/requisitos.json` y los issues abiertos y cerrados. Para consultas o ideas por evaluar no abras tickets.
- Para cada requisito nuevo, registra el siguiente ID libre `REQ-NNN`, la prioridad y criterios verificables en el JSON. Conserva los ID existentes.
- Crea el issue correspondiente en este repositorio usando el título `[REQ-NNN] Título` y el marcador HTML `<!-- requisito:REQ-NNN -->` en el cuerpo. Reutiliza el issue si existe. Si no dispones de acceso de escritura, deja la entrada para la sincronización de GitHub Actions e indica que está pendiente.
- El repositorio es público. Resume el requisito sin incluir secretos, conversaciones ni datos privados. Vincula el PR al issue y usa `Closes #N` únicamente si se completan sus criterios.

## Desarrollo

- Instala con `python -m pip install -e '.[test]'` y comprueba con `python -m unittest discover -s tests` y `python scripts/sincronizar_backlog.py --validar`.
- Usa datos sintéticos o copias temporales para pruebas. Evita consultar tiendas reales y escribir en la base de trabajo durante las pruebas.
