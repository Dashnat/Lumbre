# Lumbre

<p align="center">
  <a href="https://github.com/Dashnat/Lumbre/releases/latest/download/Lumbre-Windows.zip">
    <img src="docs/img/descargar.png" width="380" alt="Descargar Lumbre para Windows">
  </a>
</p>

Un reproductor de vídeo y música y visor de fotos para tu computadora. Reúne tus vídeos, imágenes
y canciones en una biblioteca, recuerda por dónde ibas y permite retocar fotos sin tocar el original. Funciona sin
cuentas, sin anuncios y sin subir nada a internet.

![Pantalla de inicio de Lumbre](docs/img/inicio.png)

## Usar en Windows

No hay que instalar nada, ni Python ni ningún otro programa.

1. Pulsa el botón de arriba, o [este enlace](https://github.com/Dashnat/Lumbre/releases/latest/download/Lumbre-Windows.zip), y se descarga
   `Lumbre-Windows.zip`.
2. Haz clic derecho en el ZIP y elige **Extraer todo**. No abras el programa desde dentro del ZIP.
3. Entra en la carpeta `Lumbre` y haz doble clic en **Lumbre.exe**.

El ZIP trae el programa (`Lumbre.exe` y su carpeta `_internal`) y además todos los archivos de
este repositorio. El botón verde **Code → Download ZIP** de GitHub **no** incluye el programa: usa
el botón de descarga de arriba.

Deja `Lumbre.exe` en su carpeta: necesita los archivos que tiene al lado. Para tener un acceso en
el escritorio, haz clic derecho en él → **Enviar a → Escritorio** (en Windows 11, primero
**Mostrar más opciones**).

La primera vez puede aparecer **Windows protegió su PC**, porque el programa no está firmado. Pulsa
**Más información → Ejecutar de todas formas**.

Cuando hay una versión nueva, Lumbre lo dice al abrirse y la instala si aceptas; tu biblioteca y
tus ajustes se conservan. Para saberlo pregunta a GitHub cuál es la última, sin enviar nada tuyo,
y se puede apagar en **Configuración → Actualizaciones**. Para quitar Lumbre, borra la carpeta.

## Primeros pasos

- **Ver un archivo suelto:** pulsa **Abrir archivo** o arrástralo a la ventana.
- **Crear tu biblioteca:** entra en **Vídeos**, **Imágenes** o **Música** y pulsa **Añadir
  carpeta**. Los archivos aparecen agrupados en carpetas (o todos juntos con **Todo**). Quitar la
  carpeta de la biblioteca no borra nada del disco.
- **Abrir una carpeta:** la flecha junto a **Abrir archivo** tiene **Abrir carpeta**.
- **Cómo se ven:** iconos grandes, iconos pequeños, solo imagen o solo texto, con un control de
  tamaño.
- **Más opciones de un archivo:** pasa el ratón y pulsa **⋯** (o clic derecho) para reproducirlo a
  continuación, añadirlo a una lista, marcarlo como favorito, cambiar su carátula, ver sus
  propiedades, renombrarlo, copiarlo, moverlo o enviarlo a la papelera.

## Música y listas

- **Importar música** añade canciones sueltas; cada una muestra la carátula que lleva dentro (o un
  `cover.jpg` de su carpeta).
- Las **listas** admiten vídeos, canciones y fotos, y un archivo no entra dos veces en la misma.
- **Carátulas:** en el menú **⋯** de una canción o un vídeo, **Cambiar carátula** y después
  **Guardar carátula en el archivo** (MP3, M4A y MP4), para que la foto vaya con él a otra
  computadora. Sin ese segundo paso, la foto solo se ve en Lumbre, en este equipo.
- **Exportar** guarda la lista en un archivo `.lumbre`. Guarda dónde está cada archivo, no los
  archivos: en otro equipo, copia también tus archivos y Lumbre los busca por nombre.

## Vídeos

![Reproductor con subtítulos](docs/img/reproductor.png)

- Continúa cada vídeo donde lo dejaste.
- Al volver atrás queda en pausa en una barra inferior; al pulsarla vuelves al vídeo. Se puede
  dejar sonando desde **Configuración**.
- Eliges qué pasa al terminar (siguiente, siguiente en pausa o nada) y cuántos segundos saltan las
  flechas.
- Si cambias brillo, color o giro, al salir puedes **Actualizar vídeo** (reescribe el original; el
  anterior va a la papelera) o **Crear una copia**.
- Velocidad de 0,25x a 4x, repetición y orden aleatorio.
- Subtítulos (SRT, ASS, SSA, VTT e incrustados) con ajuste de tamaño, color y sincronía.
- Elección de pista de audio, ecualizador (Normal, Más graves, Suave, Dinámico, Claro, Más
  agudos, Voces y Cine) y normalización del volumen. Los números se pueden escribir.
- La velocidad, el ecualizador, la sincronía y las pistas elegidas se quedan **en cada archivo**:
  otro archivo empieza como fue grabado. El volumen es el mismo para todos.
- Si prefieres un solo ecualizador, en Configuración puedes usar el mismo para toda la música y
  otro para todos los vídeos.
- Pantalla completa, minirreproductor, zoom, giro, brillo y contraste.
- Formatos: MP4, MKV, AVI, MOV, WebM, MPG, TS, FLV, WMV, OGV y 3GP, entre otros. Lo que se pueda
  reproducir depende también de cómo esté codificado cada archivo.

## Fotos

![Edición de una foto](docs/img/editar-foto.png)

- Zoom, tamaño real, presentación (tiempo, orden, transición) y datos de la cámara (incluida la ubicación, si la foto la trae).
- Pulsa **Editar** para recortar, girar, voltear y ajustar luz y color.
- **El original nunca se modifica:** los cambios se guardan en una copia.
- Formatos: JPG, PNG, WebP, GIF, BMP, TIFF, ICO, SVG, HEIC, AVIF y RAW de cámara.

## Atajos de teclado

| Tecla | Acción | Tecla | Acción |
|---|---|---|---|
| Espacio | reproducir o pausar | F | pantalla completa |
| ← → | saltar (10 s) / foto anterior o siguiente | Esc | salir o volver |
| ↑ ↓ | volumen | M | silenciar |
| N / P | siguiente / anterior | Ctrl+M | minirreproductor |
| [ ] / Retroceso | velocidad | V | subtítulos |
| + − 0 | zoom de la foto | R | girar |
| I | información | D | favorito |
| S | presentación | Ctrl+F / Ctrl+O | buscar / abrir |

Todos menos Esc se cambian en **Configuración → Atajos de teclado**.

Gestos táctiles sobre el vídeo: doble toque a los lados para saltar, deslizar en horizontal para
avanzar o retroceder, deslizar en vertical para volumen (derecha) o brillo (izquierda), pellizcar
para ampliar.

## Tus datos

La biblioteca, las listas y los ajustes se guardan en tu computadora, en
`%LOCALAPPDATA%\Lumbre\data`. Las miniaturas están en `%LOCALAPPDATA%\Lumbre\cache` y se pueden
borrar.

## Lo que todavía no hace

- No hay versión para celular.
- No busca subtítulos en internet.
- No reproduce contenido con DRM (como el de Netflix) ni envía a Chromecast, AirPlay o DLNA.
- No tiene salida HDR.

## Estado

Versión 1.0, la primera. Las pruebas automáticas pasan en Linux y Windows, pero en
máquinas **sin tarjeta gráfica ni sonido**, así que en tu equipo puede aparecer algún fallo. En
macOS no se ha probado. El detalle está en
[funcionalidades y limitaciones](docs/FUNCIONALIDADES.md).

## Licencia

Lumbre es software libre: puedes usarlo, estudiarlo, cambiarlo y compartirlo según la
[GNU GPL, versión 3 o posterior](LICENSE). Se ofrece sin ninguna garantía. Las bibliotecas que usa
tienen sus propias [licencias](docs/LICENCIAS.md).

## Sobre los archivos de este repositorio

Son el código con el que se fabrica la aplicación, y el ZIP los incluye junto al programa.
`Lumbre.exe` lleva su propia copia dentro, así que no necesitas abrirlos y cambiarlos no modifica
el programa. Hacen falta para corregirlo o sacar versiones nuevas.

## Documentación

- [Funcionalidades y limitaciones](docs/FUNCIONALIDADES.md)
- [Trabajar con el código](docs/DESARROLLO.md)
- [Arquitectura](docs/ARQUITECTURA.md)
- [Decisiones técnicas](docs/DECISIONES.md)
- [Dependencias y licencias](docs/LICENCIAS.md)
- [Pruebas](docs/PRUEBAS.md)
- [Informe de la fase 0](docs/FASE_0.md)
