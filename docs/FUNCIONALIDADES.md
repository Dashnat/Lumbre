# Funcionalidades y limitaciones

Todo lo de la primera parte se ha ejercitado en Linux, en un contenedor con pantalla virtual y
OpenGL por software. La segunda parte es lo que **no** hace o **no** se ha podido comprobar.

## Funciona

**Vídeo.** Reproducir, pausar, detener, reiniciar, saltar, anterior y siguiente, pasar solo al
siguiente, repetir uno o la lista, aleatorio. Línea de tiempo arrastrable con vista previa al
pasar el ratón o arrastrar. Continuar donde se dejó. Velocidad de 0,25x a 4x (con las intermedias y un valor
propio), conservando el tono. Volumen, silencio, rueda, pista de audio, ecualizador de 10 bandas
con preajustes suaves que no distorsionan, normalización, retardo de audio, elección de salida y
canales. Velocidad, ecualizador, normalización, sincronías, pistas elegidas y subtítulos ocultos se
guardan por archivo. En Configuración se puede usar en cambio un ecualizador común para toda la
música y otro para todos los vídeos; los de cada archivo se conservan para cuando se apague. Subtítulos SRT,
ASS, SSA, VTT e incrustados: detección, carga manual, tamaño, color, tipografía, posición, fondo,
contorno y sincronía. Pantalla completa, minirreproductor, proporción, rellenar o recortar, zoom
con desplazamiento, giro de 90 en 90, espejo, brillo, contraste, saturación, gamma, panel de
información técnica.

**Música.** MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA y AIFF, con título, artista y carátula
(la incrustada o un `cover.jpg` de la carpeta). Importar canciones sueltas.

**Al salir del reproductor.** El archivo queda en una barra inferior (imagen, barra de avance y
controles); los vídeos se pausan salvo que se pida lo contrario. Cola con miniaturas y duración,
«reproducir a continuación», y elegir qué pasa al terminar un vídeo.

**Guardar ajustes de un vídeo.** Brillo, contraste, saturación, gamma, giro y espejo se pueden
aceptar o deshacer por separado, y al salir guardarse en el original o en una copia.

**Carátulas.** Elegir como portada de una carpeta, lista, canción o vídeo cualquier imagen o
vídeo; guardar aparte la carátula que un archivo lleva dentro; y escribir la elegida dentro de un
MP3, M4A o MP4, sin volver a codificar el sonido ni el vídeo.

**Fotos.** Abrir una o una carpeta, presentación, ajustar, rellenar, tamaño real, zoom con rueda o
pellizco, desplazamiento, giro, espejo, panel con datos del archivo y EXIF (incluido GPS).
Formatos: JPG, PNG, WebP, GIF (animado), BMP, TIFF, ICO, SVG, HEIC, AVIF y RAW.

**Edición.** Recorte, giro, volteo, enderezado, exposición, brillo, contraste, luces, sombras,
saturación, temperatura, nitidez, escala de grises y filtros, con deshacer y rehacer. Siempre se
guarda una copia; antes de perder cambios sin guardar, la aplicación pregunta.

**Archivos.** Favoritos, renombrar, copiar, mover, enviar a la papelera (con confirmación), copiar
la ruta, mostrar en la carpeta, selección múltiple. Nada sobrescribe un archivo existente. Copiar
y mover se hacen en segundo plano.

**Personalización.** Tres estilos completos y seis colores, en claro y oscuro; ocultar y ordenar los
bloques de Inicio y los apartados del menú; apartado **Temas** con seis temas para toda la app
(cinco con fondo en movimiento) y diez pantallas de canción, con vista previa; animaciones
que se pueden apagar; «Deshacer» al quitar de una lista; búsqueda que ofrece lo parecido cuando no
hay resultados exactos.

**Biblioteca.** Carpetas añadidas y quitadas sin borrar nada, detección de altas y bajas,
miniaturas guardadas, búsqueda por nombre (y por título o artista) con filtros, historial,
recientes, carpetas como mosaicos en Vídeos, Imágenes y Música, cuatro formas de verlos, listas
sin repetidos con su color, importación y exportación (`.lumbre` y M3U). Tamaño de la interfaz al
instante. Temas claro, oscuro y del sistema; atajos configurables.

**Actualizaciones (solo el programa de Windows).** Al abrirse pregunta en las *Releases* del
repositorio cuál es la última versión. Si hay una más nueva ofrece instalarla: la descarga,
comprueba que es la publicada (tamaño y SHA-256), se cierra, cambia `Lumbre.exe` y `_internal`, y
se vuelve a abrir. Si el cambio falla, queda la versión anterior. La biblioteca y los archivos que
haya al lado del programa no se tocan. El aviso no sale encima de un vídeo ni de una foto, y la
búsqueda al abrir se apaga en Configuración.

Límites: **hasta que el repositorio sea público no encuentra ninguna versión**. La primera versión
con el aviso hay que instalarla a mano. Los demás archivos del ZIP (código y documentos) se quedan
como estaban. La comprobación SHA-256 detecta una descarga dañada, no una publicación hecha por
alguien que controle la cuenta de GitHub. Si la carpeta no se puede escribir (por ejemplo,
*Archivos de programa*), no se instala y lo dice.

## No hace

- **Buscar subtítulos en internet.** Necesita cuenta y clave de un proveedor.
- **Compartir** desde la aplicación.
- **Imagen en imagen del sistema.** Hay un minirreproductor siempre encima, que algunos
  compositores (Wayland) pueden no respetar.
- **Salida HDR.** El contenido HDR se convierte a SDR. Dolby Vision puede verse con colores
  incorrectos.
- **DRM, Chromecast, DLNA, AirPlay** y direcciones de red.
- **Giro libre del vídeo:** solo de 90 en 90. En fotos sí hay giro libre.
- **Estilo de subtítulos ASS/SSA:** se respeta el del autor; la posición puede no moverlos.
- **Editar imágenes animadas.**

## Sin comprobar

- **macOS:** ni una sola ejecución.
- **Windows:** solo en la máquina de GitHub Actions (OpenGL por software y sin audio), donde
  pasan las pruebas y el programa del ZIP reproduce vídeo, abre PNG y HEIC, lee carátulas y
  guarda una copia de un vídeo con ajustes.
- **Aceleración por hardware:** sin GPU. Los ajustes llegan al motor, pero no se sabe si la usa.
- **Audio real:** sin tarjeta de sonido. No se ha oído nada; multicanal sin probar.
- **Pantalla táctil real:** los gestos se han probado con eventos táctiles simulados.
- **RAW de una cámara real:** solo un DNG sintético generado por las pruebas. CR2, CR3, NEF, ARW y
  los demás dependen de LibRaw.
- **Rendimiento en tu equipo:** las medidas son con fotos pequeñas sintéticas (ver abajo).

## Limitaciones conocidas

- Guardar ajustes en un vídeo lo vuelve a codificar: tarda según su duración, pierde algo de
  calidad y sale en 8 bits, con **una** pista de audio y sin subtítulos incrustados (se avisa
  antes). WMV, MPG, 3GP y otros no se pueden reescribir: se ofrece una copia en MP4.
- La carátula elegida se queda en Lumbre hasta que pulses **Guardar carátula en el
  archivo**. Solo sirve para MP3, M4A, MP4 y M4V, reemplaza la que tuviera y no se puede deshacer.
  Algunas galerías y reproductores muestran un fotograma del vídeo aunque lleve carátula.
- Las listas exportadas no llevan las carátulas elegidas.
- Con un ecualizador activo el sonido baja hasta unos 4 dB (lo que suben las bandas), para que no
  distorsione. Por encima de 100 de volumen sí puede distorsionar.
- El estilo de los subtítulos (tamaño, color, tipografía) sigue siendo el mismo para todos.
- Una lista `.lumbre` guarda rutas y nombres, no los archivos.
- Las carpetas de Vídeos, Imágenes y Música son las que contienen archivos directamente; no se
  muestran una dentro de otra.
- «Quitar de la biblioteca» solo existe para archivos sueltos importados; los de una carpeta se
  quitan quitando la carpeta.
- Las copias editadas se guardan en JPG, PNG, WebP o TIFF, en 8 bits y color sRGB. De un original
  RAW o HEIC sale un JPG. Conservan fecha, cámara y GPS, pero no las notas privadas del
  fabricante. En JPG la transparencia se vuelve blanca.
- El visor reduce las imágenes de más de 8192 píxeles de lado; la previsualización al editar usa
  una versión de 1600.
- Un nombre de archivo que no sea texto UTF-8 válido se omite con un aviso.
- Una lista M3U no puede guardar nombres con saltos de línea; se omiten.
- Al cerrar la aplicación durante una copia o un movimiento, espera a que termine sin mostrar
  progreso. No hay barra de progreso ni cancelación.
- Si se cambia de sección mientras las miniaturas aún se están creando, Qt puede anotar en el
  registro avisos inofensivos («Cannot create delegate»).
- Cambios muy dispersos en una lista (por ejemplo, al afinar una búsqueda) la recargan desde
  arriba.
- Con Recientes, al volver de un archivo la lista se reordena y empieza arriba.

## Rendimiento medido

10 000 fotos sintéticas en 100 carpetas, sin GPU:

| Operación | Tiempo (dos mediciones) |
|---|---|
| Arranque sin biblioteca | 0,5 s |
| Primer análisis | 0,4 s (la interfaz se detiene como mucho 37 ms) |
| Abrir Imágenes | 121–134 ms |
| Ordenar | 87–142 ms |
| Buscar, por pulsación | 80–145 ms |
| Desplazamiento, peor paso | 31–37 ms |
| Volver a analizar | 0,5 s (pausa máxima 146 ms) |
| Memoria máxima del proceso | 418 MB |

Con fotos grandes reales, crear las miniaturas tardará bastante más; se hace en segundo plano.
