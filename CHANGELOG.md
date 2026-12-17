# Historial de cambios

## 2.0.1

- La compilación portátil incluye el archivo adicional de configuración TLS cuando lo requiere la distribución de Python.
- La prueba integrada crea un contexto HTTPS con validación de certificados antes de comprobar la interfaz.
- Las consultas distinguen errores de conexión, tiempos de espera y respuestas inválidas. Se puede reintentar sin pasar por el importador.
- La opción `--actualizar` revisa los envíos en curso una vez al abrir la aplicación.

## 2.0.0

- Vista de envíos guardados, filtros y selector de instantáneas.
- Mapa de OpenStreetMap con capas logísticas y alternativa provincial local.
- Avisos configurables mediante ntfy y revisión periódica de envíos en curso.
- Configuración y catálogos personales separados del código fuente.
- Ejemplo ficticio y pruebas automatizadas en Windows.
