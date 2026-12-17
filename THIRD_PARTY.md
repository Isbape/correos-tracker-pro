# Componentes de terceros

## Archivos distribuidos con las fuentes

- [Leaflet 1.9.4](https://leafletjs.com/) aporta la biblioteca, la hoja de estilos y los iconos de capas en `ui/map`. Se incluye el [texto de su licencia BSD de dos cláusulas](ui/map/LICENSE-Leaflet.txt).
- Los límites provinciales de `ui/map/spain.js` proceden de CartoDB Common Data a través de [Click That Hood](https://github.com/codeforgermany/click_that_hood/blob/main/public/data/spain-provinces.geojson). La copia conserva la geometría y el nombre de cada provincia. [Metadatos de origen](https://github.com/codeforgermany/click_that_hood/blob/main/public/data/spain-provinces.metadata.json).
- La captura de la guía muestra cartografía © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). La aplicación solicita las teselas visibles al abrir el mapa online. Consulta la [política del servicio de teselas](https://operations.osmfoundation.org/policies/tiles/).

## Dependencias de ejecución

El repositorio instala las dependencias desde `requirements.txt`. El paquete portátil incluye el [intérprete de Python para Windows](https://www.python.org/downloads/release/python-31210/) y las bibliotecas dinámicas de [PySide6](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=6.9.3) y [Qt 6.9.3](https://download.qt.io/archive/qt/6.9/6.9.3/submodules/). Los textos GPL y LGPL y la licencia de Python se encuentran en `runtime` en la distribución portátil. Los paquetes de Python incluyen sus propios metadatos en `runtime/Lib/site-packages`.

## Servicios opcionales

- [Localizador público de Correos](https://www.correos.es/es/es/herramientas/localizador/envios).
- [Interfaz HTTP de ntfy](https://docs.ntfy.sh/publish/). El servidor se configura en la aplicación.

Este documento recoge atribuciones de terceros. No establece una licencia para el código propio del proyecto.
