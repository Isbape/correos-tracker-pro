# Contribuir a Correos Tracker Pro

Prepara el entorno con los comandos del [README](README.md). Crea una rama para el cambio y describe el problema que resuelve.

## Antes de enviar cambios

1. Ejecuta las pruebas unitarias y la prueba gráfica en Windows.
2. Usa la demostración ficticia en los informes y pruebas. Evita publicar códigos reales, datos personales, tokens, cookies, temas privados de ntfy y capturas sin revisar.
3. Comprueba los archivos preparados mediante `git diff --cached --stat` y `git diff --cached`. El repositorio incluye plantillas de catálogo. Los ajustes del perfil y los paquetes portátiles se guardan por separado.
4. Si modificas una regla logística, indica su procedencia y distingue las observaciones verificables de las estimaciones. No atribuyas un centro exacto a un código basándote únicamente en su prefijo.

## Organización

- `core/` contiene el cliente público, el análisis de respuestas, SQLite, los avisos, los catálogos y los cálculos de ruta y entrega.
- `ui/` contiene la interfaz de escritorio y el mapa Leaflet.
- `data/` contiene las plantillas públicas. Si cambias una plantilla, prueba el primer inicio en un perfil temporal para comprobar la copia.
- `tests/` incluye pruebas unitarias y una comprobación gráfica sin conexiones externas.
