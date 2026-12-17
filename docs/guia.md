# Guía de uso

[Volver al proyecto](../README.md)

## Migrar los catálogos

En el primer inicio se copian las plantillas de `data/` al directorio `%LOCALAPPDATA%\CorreosTrackerPro\data`. Solo se crean los archivos que faltan. Para trasladar cambios de una instalación anterior, abre la aplicación una vez, ciérrala y haz una copia de seguridad de ambos directorios. Copia los JSON personalizados de la instalación antigua al directorio del perfil. Revisa los cambios antes de sustituir un catálogo ya personalizado. El historial de SQLite conserva su ubicación anterior.

Los ajustes de red se leen de `connection.json` en el perfil. El archivo `data/connection.example.json` se utiliza como plantilla en una instalación nueva. Evita guardar credenciales en las plantillas del proyecto.

## Explorar la aplicación

- **Mis envíos** reúne los bultos guardados. Busca por código, expedición, estado o destino y filtra por entregados o en curso. Pulsa **Abrir seguimiento** para ir a la cronología.
- En **Mapa de red**, OpenStreetMap muestra carreteras, poblaciones y nombres de calles. Pulsa **OpenStreetMap** para cambiar al mapa provincial local. Si falla la descarga del mapa se recupera la vista provincial. La escala y el menú **Capas** permiten explorar la red. Abrir la vista online solicita las teselas de la zona visible a OpenStreetMap. Las etiquetas, el histórico y los códigos de envío se dibujan localmente. Las líneas siguen representando tramos estimados entre centros.
- El tema claro u oscuro se conserva para el siguiente inicio. La actualización reutiliza la base de datos de la primera versión.

## Configurar ntfy y la revisión automática

1. Crea o elige una suscripción en tu cliente ntfy. Es preferible usar un tema privado con permisos de lectura y escritura restringidos.
2. En **Avisos y ajustes**, escribe la URL base de tu servidor, por ejemplo `https://ntfy.sh`, y el tema por separado. Para un servidor propio utiliza su URL HTTPS. También se admite HTTP en el equipo local. Si requiere autenticación, introduce el token de publicación sin el prefijo Bearer. Al editar el servidor se limpia el token para evitar enviarlo al destino equivocado.
3. Pulsa **Enviar prueba**. Esto publica un mensaje de prueba en el tema seleccionado sin datos de envíos. Confirma su recepción en tu dispositivo.
4. Marca **Activar notificaciones** y pulsa **Guardar ajustes**. Los avisos se generan al incorporar un bulto por consulta o importación, o cuando cambian los eventos, la entrega prevista, Modify o aduanas. Se envía el estado del último evento y la hora si están disponibles. El código se limita a sus últimos cuatro caracteres salvo que marques expresamente la opción de mostrarlo completo. Abrir el ejemplo sin guardarlo no genera avisos. Activar ntfy no reenvía el historial.
5. Para recibir cambios sin intervención manual, activa **Revisar envíos sin entregar**, elige entre 15 minutos y 6 horas y guarda. La aplicación debe estar abierta, aunque puede estar minimizada. **Revisar ahora** hace una pasada inmediata. Se consulta una vez por expedición en cada ciclo. Si Correos requiere validación, utiliza la importación manual.
6. Si una publicación falla, comprueba los datos del servidor y pulsa **Reintentar fallidos**. Si el servidor recibió el aviso pero no se obtuvo su confirmación, repetirlo podría duplicarlo. Al cambiar de servidor o tema, o al desactivar ntfy, se descartan los avisos pendientes y fallidos. Los textos de los avisos se conservan en SQLite junto con el historial. La configuración, incluido el token, se protege mediante DPAPI de la cuenta de Windows.

El localizador busca por código de seguimiento. No utiliza ninguna cuenta de correo electrónico. Las notificaciones y la consulta periódica están desactivadas inicialmente. Consulta la [documentación de publicación de ntfy](https://docs.ntfy.sh/publish/) y la [atribución de OpenStreetMap](https://www.openstreetmap.org/copyright).

## Primer inicio

1. Si usas el ZIP de Windows, extrae **toda la carpeta** a una ubicación con permiso de escritura. Conviene una ruta corta. Si ya tienes la carpeta completa, puedes usarla directamente.
2. Abre **Iniciar.cmd** con doble clic. Al iniciar por primera vez verás el ejemplo de Zaragoza. El ejemplo se lee del disco sin guardarlo en el historial y sin enviarlo a Correos.
3. En **Mapa de red**, pulsa **Mi ruta** para encuadrar el envío o **Toda la red** para ver la Península y las islas. Abre **Capas** a la derecha y pulsa un punto o una línea para consultar su ficha. Arrastra la separación horizontal para ampliar el detalle.
4. En **Seguimiento**, usa **Pegar JSON** para introducir una respuesta. También puedes pulsar **Abrir archivo** y elegir `examples/zaragoza.json` para crear la primera instantánea de prueba.
5. En **Datos y cambios**, activa **Diff con la anterior** tras una segunda importación. Para ensayarlo, pega otra vez el ejemplo cambiando el valor de `date_delivery_sum` de `null` a una cadena. El selector superior permite volver a una instantánea anterior.

Para diagnosticar errores de inicio con la versión portátil, abre PowerShell dentro de la carpeta y ejecuta estos comandos.

```powershell
.\runtime\python.exe -B -X utf8 -m unittest discover -s tests -v
.\runtime\python.exe -B -X utf8 -m tests.smoke_gui
.\runtime\python.exe -B -X utf8 main.py
```

La prueba gráfica requiere una sesión de escritorio. Usa una base de datos en memoria, copias temporales de los catálogos y una respuesta simulada.

## Instalación desde las fuentes

Instala Python 3.12 x64 con el lanzador de Windows. Extrae el ZIP de fuentes. Desde PowerShell en el directorio que contiene `main.py`, ejecuta lo siguiente. La instalación de dependencias necesita conexión a internet.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.smoke_gui
.\.venv\Scripts\python.exe main.py
```

Después de la instalación también puedes utilizar **Iniciar.cmd**. Si coexisten ambos entornos, el lanzador prefiere `runtime`.

## Consulta pública y privacidad

- Para consultar por internet, escribe el código de seguimiento y pulsa **Consultar / Actualizar**. Al actualizar un bulto se utiliza su código de expedición cuando está disponible. Si vuelven varios paquetes, el selector permite abrir cada etiqueta.
- Si Correos exige validación o la respuesta es incompatible, puedes reintentar o abrir la web. Para importar una respuesta, usa **Pegar JSON** en Seguimiento. Pulsa **Localizador oficial** y completa la consulta en tu navegador. En las herramientas de desarrollo, abre **Red → Fetch/XHR**, elige la petición **envios** y copia el contenido de **Respuesta**. Pega solo el JSON de seguimiento. Evita copiar cookies, cabeceras, credenciales o peticiones de inicio de sesión.
- La consulta utiliza la [página pública de Correos](https://www.correos.es/es/es/herramientas/localizador/envios) como referencia. La dirección del servicio puede cambiar. Se configura en `%LOCALAPPDATA%\CorreosTrackerPro\data\connection.json` con `url` y `headers`. El cliente añade los parámetros `text` y `language=ES`, mantiene cookies en memoria y evita redirecciones automáticas.
- `refresh_url` está vacío por defecto. Si existe un flujo público autorizado de renovación, configura la URL HTTPS de Correos y `refresh_method` (GET o POST). Tras un HTTP 401 se hace un único intento de renovación y se repite la consulta. `token_field` permite una ruta con puntos, por defecto `access_token`. Una cadena vacía indica renovación por cookies. No se incluyen claves, acceso a intranets ni automatización de captchas.
- El indicador Modify refleja el bloque `modify` recibido. Comprueba en la página oficial si todavía se puede modificar la entrega. La aplicación no solicita cambios de reparto, no inicia gestiones aduaneras y no comparte códigos de seguimiento con el servicio cartográfico.
- Las instantáneas contienen el JSON completo y se guardan sin cifrado adicional en `%LOCALAPPDATA%\CorreosTrackerPro\history.sqlite3`. Para hacer una copia, cierra la ventana y copia ese archivo y la carpeta `data`. El historial y los catálogos editables pertenecen al perfil de Windows. El ejemplo distribuido emplea una etiqueta ficticia con el prefijo PKDEMO. El cliente público rechaza la consulta de los dos identificadores de demostración.
- Cada respuesta válida genera una instantánea. Una lista vacía se registra sin crear un bulto seleccionable. Los cambios se comparan con la instantánea anterior del mismo código. El diff textual compara todo el documento, incluidos otros bultos.

## Cómo interpretar las estimaciones

**Pruebas disponibles.** Los eventos se presentan por fecha y hora. La regla de sincronización detecta una admisión hasta una hora después de una clasificación de la misma provincia. Conserva el evento y evita interpretar el alta administrativa como un traslado físico de vuelta. Los registros sin fecha válida quedan identificados y se excluyen del cálculo.

**Etiquetas.** Se usa el desglose de 2, 6, 7, 2, 5 y 1 caracteres indicado en el encargo cuando encaja el formato. No se valida el algoritmo del carácter de control. Para otros formatos se conserva el contenido original. Se puede indicar un CP español en el mapa y elegir importación o exportación para el cálculo actual.

**Ubicaciones.** VERIFICADO significa que hay una coincidencia en el catálogo local. Solo se precargan los códigos `5026894` y `5004996`, según el catálogo inicial. Una coincidencia de prefijo sitúa la provincia. Para Barcelona se distingue el CP `080xx` del resto de `08xxx`. Un CODIRED sin alias que empiece por 08 no permite hacer esa distinción.

**Mapa.** Un punto verde indica que se ha recibido una lectura exacta o provincial. La línea verde continua une dos referencias sucesivas leídas que tienen arista directa. Confirma los extremos al nivel disponible, sin acreditar el vehículo ni la carretera. Si hay saltos intermedios sin lecturas, se presentan como inferidos. El naranja discontinuo identifica el primer tramo probable si hay un evento reciente y la hora es compatible. Los tráileres se resaltan en la franja orientativa de 23 a 05 h. Tras 24 h sin lecturas se deja de indicar tránsito actual. Los demás enlaces son proyecciones. Los vehículos se diferencian por grosor, curvatura y ficha interactiva.

La línea sigue un grafo de coste relativo mediante Dijkstra. Las rutas, funciones y asignaciones territoriales son editables. Las coordenadas son referencias de cabecera aproximadas. El mapa no contiene posiciones GPS, horarios internos, matrículas ni un inventario oficial de todas las instalaciones. En el caso de prueba el recorrido es Zaragoza → Madrid → Valladolid → Zamora → Puebla de Sanabria → Rioconejos. Para un CP sin última milla registrada, la geometría se detiene en la referencia conocida. Los itinerarios internacionales se limitan al lado español. Aduanas activas sugieren OCI salvo exportación identificada o elegida.

**Entrega.** La fecha de Correos tiene prioridad. En su ausencia se parte de la última clasificación o admisión válida, en hora peninsular. Los plazos iniciales son 24–48 h para PK y 48–72 h para PQ. Las horas generadas delimitan la ventana aritmética, sin garantizar una hora concreta de visita. El cálculo avisa de salidas rurales, cambios de turno, ventanas vencidas y fines de semana. Una clasificación entre 22 y 23 h amplía el margen local en un día. Campaña alta añade 24 h al máximo. En el archivo de conexión del perfil de Windows, añade festivos a `holidays` en formato `AAAA-MM-DD`. La lista inicial está vacía. No se aplica el plazo peninsular a destinos insulares, Ceuta, Melilla o tráfico internacional detectado. Un nuevo cálculo usa los catálogos actuales incluso al consultar instantáneas antiguas.

## Ampliar la red

1. En **Catálogos → Centros**, crea primero el nodo de reparto. Elige un ID único y un tipo como CT, CTL, UR o USE. Escribe listas JSON para prefijos y coordenadas, por ejemplo `["49"]` y `[41.50,-5.75]`. Para un punto de destino, indica su CP exacto y el campo rural como `true` o `false`.
2. En **Rutas dirigidas**, elige origen, destino, capa, vehículo y corredor. Introduce los productos como `["PK","PQ"]`. Un coste menor favorece la arista. Los productos sin soporte tienen un coste triple. PK favorece tráileres y vuelos. Añade el sentido inverso por separado cuando corresponda. El horario opcional es informativo y se muestra al pulsar la línea. Guarda `null` si se desconoce.
3. Desde el evento, pulsa **Asignar nombre exacto a este CODIRED** solo cuando tengas confirmado el centro. Puedes modificar o eliminar la asociación en el catálogo. Las claves provinciales, los centros requeridos y los nodos con referencias están protegidos por validaciones.
4. En **Productos**, edita nombre, prioridad y horas como `[24,48]` o `null`. La aplicación no estima un plazo sin horas. PA, CK, RF y CD empiezan sin confirmar.
5. Al guardar se comprueban las referencias y se sustituye el JSON correspondiente. Para editar los archivos a mano cierra antes la aplicación, usa UTF-8 y conserva una copia de seguridad. Las pruebas de catálogo utilizan las plantillas públicas.
