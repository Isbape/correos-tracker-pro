# Correos Tracker Pro

Seguimiento de envíos de Correos España para **Windows x64**. Consulta un código, importa la respuesta del localizador y compara qué ha cambiado desde la última lectura. Puedes probar la interfaz con un envío ficticio sin configurar cuentas ni notificaciones.

![Mapa de demostración con la ruta estimada de Zaragoza a Rioconejos](docs/mapa.png)

*Vista de demostración. Cartografía de [OpenStreetMap y sus colaboradores](https://www.openstreetmap.org/copyright).*

## Qué puedes hacer

- Encontrar envíos guardados por código, destino o estado y comparar dos consultas en el inspector JSON.
- Consultar lecturas CODIRED, distinguir coincidencias exactas de ubicaciones provinciales y editar el catálogo local.
- Explorar la red en Leaflet con OpenStreetMap o con la vista provincial sin conexión.
- Ver la fecha de entrega publicada por Correos o, si falta, una estimación local con sus supuestos.
- Recibir avisos opcionales por ntfy cuando se añade un envío o cambia su seguimiento.

**Proyecto independiente de Correos.** Las rutas entre lecturas son estimaciones, las coordenadas son aproximadas y la aplicación no proporciona localización GPS. Las consultas públicas pueden requerir validación en el navegador. En ese caso puedes importar el JSON manualmente.

## Primer inicio

Si tienes el archivo portátil de Windows, extrae la carpeta completa y abre **Iniciar.cmd**. Para ejecutar el código del repositorio, instala Python 3.12 de 64 bits con el lanzador de Windows y abre PowerShell en la carpeta del proyecto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

En los siguientes inicios puedes usar **Iniciar.cmd**. También se admite Python 3.11.

1. Abre **Seguimiento** y escribe un código de envío o de expedición.
2. Pulsa **Consultar / Actualizar** o usa **Pegar JSON** para cargar una respuesta local.
3. En **Datos y cambios**, compara la última instantánea con la anterior. En **Mapa de red**, activa las capas que te interesen.
4. Si quieres recibir notificaciones, configura tu servidor y el tema en **Avisos y ajustes**. La revisión periódica funciona con la aplicación abierta.

## Datos y privacidad

La aplicación guarda el historial y los catálogos editables en `%LOCALAPPDATA%\CorreosTrackerPro`. Las plantillas incluidas en Git se copian al perfil la primera vez. Las actualizaciones conservan las copias existentes. Si vienes de una versión que guardaba catálogos junto al ejecutable, consulta la [guía de migración](docs/guia.md#migrar-los-catálogos).

El historial contiene las respuestas completas sin cifrado adicional. Los ajustes de ntfy se protegen con la cuenta de Windows. La revisión automática y las notificaciones están desactivadas al inicio. El mapa online solicita las teselas de la zona visible. Evita compartir bases de datos, capturas de envíos personales o tokens.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.smoke_gui
```

Las pruebas usan datos ficticios, una base temporal, un servidor HTTP en el equipo local y respuestas simuladas. La prueba gráfica requiere una sesión de Windows. GitHub Actions incluye comprobaciones para Python 3.11 y 3.12.

## Documentación

[Guía de uso y configuración](docs/guia.md) · [Cómo contribuir](CONTRIBUTING.md) · [Componentes de terceros](THIRD_PARTY.md) · [Cambios de versión](CHANGELOG.md)
