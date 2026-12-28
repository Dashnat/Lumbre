# Fase 0: investigación y arquitectura

Nombre de trabajo de la aplicación: **Lumbre**.

## 1. Punto de partida

- Principios: no escribir decodificadores, usar libmpv o libVLC, separar la interfaz del motor y
  guardar en SQLite.
- Entorno de desarrollo: contenedor Linux (Ubuntu 24.04), **sin GPU, sin tarjeta de sonido y sin
  pantalla**. Las pruebas gráficas se hacen con un servidor X virtual y OpenGL por software.
- Se elige una pila multiplataforma; en esta fase solo Linux se puede verificar.

## 2. Tecnologías existentes

No había ninguna en el proyecto. Disponibles y comprobadas en el entorno:

| Componente | Versión probada | Uso |
|---|---|---|
| Python | 3.13 | lenguaje de la aplicación |
| PySide6 (Qt 6) | 6.12.1 | interfaz Qt Quick / QML |
| libmpv | 0.37.0 (API cliente 2.2) | reproducción |
| python-mpv | 1.0.8 | enlace con libmpv |
| SQLite | incluido en Python | persistencia |
| Pillow / pillow-heif / rawpy | 13.0.0 / 1.9.0 / 0.28.0 | imágenes, HEIC, RAW |

## 3. Motor multimedia recomendado: **libmpv**

| Opción | Ventajas | Inconvenientes | Veredicto |
|---|---|---|---|
| **libmpv** | decodifica vía FFmpeg; API de render OpenGL que permite dibujar dentro de la interfaz; subtítulos ASS con libass; aceleración por hardware | hay que gestionar OpenGL | **elegida** |
| libVLC 3 | muy compatible | integrar el vídeo bajo controles propios exige ventana nativa o copiar fotogramas por CPU | descartada |
| `<video>` de Chromium (Electron/Tauri) | interfaz web sencilla | sin garantía de MKV, HEVC, AC3, DTS ni subtítulos ASS | descartada |
| Electron/Tauri + mpv en ventana nativa | interfaz web | el vídeo tapa el HTML; superponer controles exige una segunda ventana transparente, frágil según la plataforma | descartada |

### Interfaz: Qt Quick (PySide6), no Electron ni C++

- QML permite una interfaz propia, animada y superpuesta al vídeo sin trucos de ventanas.
- Python acorta el desarrollo; el trabajo pesado (decodificar, escalar, componer) ocurre en
  código nativo (libmpv, Qt, Pillow, numpy).
- Coste asumido: arranque algo más lento que C++ y empaquetado menos compacto. Adecuado para
  una aplicación personal; si algún día se distribuye masivamente, habría que reconsiderarlo.

### Prueba de concepto (ejecutada, no supuesta)

Resultado: vídeo de libmpv dentro de una escena QML, con un panel QML encima, colores correctos.
Para llegar ahí hubo que resolver cuatro problemas que condicionan la arquitectura:

1. `QQuickFramebufferObject` produce un *segfault* en PySide6 (el FBO creado desde Python se
   libera antes de que Qt lo use). **Decisión:** dibujar el vídeo *debajo* de la escena QML.
2. Compartiendo el contexto OpenGL de Qt, los colores salían corruptos (magenta).
   **Decisión:** libmpv usa su **propio contexto OpenGL**, que comparte texturas con el de Qt.
3. Si se abre un archivo antes de crear el contexto de render, mpv desactiva el vídeo.
   **Decisión:** las cargas esperan a que la superficie esté lista.
4. Con el bucle de render multihilo de Qt la prueba se bloqueó. **Decisión:** bucle `basic`
   (un solo hilo de interfaz) y `block_for_target_time=False`.

### Comprobaciones adicionales

- Reproducidos: H.264, HEVC, AV1, VP9, MPEG-2; AAC, MP3, Opus, AC3, DTS; MP4, MKV, WebM, TS,
  FLV, AVI; señal HDR PQ reconocida.
- Imágenes: JPG, PNG, WebP, GIF, BMP, TIFF, ICO, HEIC, AVIF (Pillow + pillow-heif), SVG (Qt).
  Para RAW solo se comprobó que libraw 0.22 estaba disponible.
- Miniaturas de vídeo con la propia libmpv: **no hace falta el binario `ffmpeg`**.
- Ecualizador, normalización y corrección de tono a 2x: aceptados por el motor.

## 4. Arquitectura propuesta

```
┌──────────────────────── Interfaz (QML) ─────────────────────────┐
│ páginas · componentes · tema                                    │
└───────────────▲─────────────────────────────▲───────────────────┘
                │ propiedades, señales, slots │
┌───────────────┴──────── Controladores (ui/*.py) ────────────────┐
└──────▲───────────────▲────────────────▲────────────────▲────────┘
       │               │                │                │
  Reproductor      Biblioteca        Imágenes        Servicios
  (libmpv, cola)   (escaneo, mini-   (carga, EXIF,   (archivos, M3U)
                    aturas, búsqueda) edición)
       └───────────────┴───────┬────────┴────────────────┘
                     Núcleo: rutas, ajustes, formatos, SQLite, caché
```

Reglas: el núcleo y los dominios **no conocen QML**; la interfaz no toca SQL ni archivos; las
tareas lentas van a hilos propios, cada uno con su conexión SQLite (modo WAL).

## 5. Estructura de módulos

```
lumbre/
  src/lumbre/
    core/       rutas, ajustes, formatos
    db/         esquema, migraciones, consultas
    library/    escáner, miniaturas
    player/     motor mpv, cola de reproducción, superficie de vídeo
    images/     carga, metadatos, edición no destructiva
    services/   operaciones de archivo, listas M3U
    ui/         controladores Python y qml/ (tema, componentes, páginas)
  tests/
  docs/
```

## 6. Dependencias necesarias

De ejecución: `PySide6`, `mpv`, `Pillow`, `pillow-heif`, `rawpy`, `numpy` y la biblioteca del
sistema **libmpv**. De desarrollo: `pytest`. Ninguna más.

Licencias: PySide6 LGPL-3.0/GPL; libmpv y python-mpv GPLv2+ o LGPLv2.1+ según compilación (la
de Ubuntu debe tratarse como **GPL**); Pillow MIT-CMU; pillow-heif BSD-3 (libheif LGPL);
rawpy MIT (LibRaw LGPL/CDDL); numpy BSD. Para uso personal no hay obligaciones adicionales;
**si se distribuye**, hay que cumplir GPL (publicar el código) y revisar patentes de H.264/HEVC.

## 7. Limitaciones técnicas

- **HDR:** con la API de render de la versión probada se convierte a SDR (*tone mapping*). No hay
  salida HDR real. Dolby Vision puede verse con colores incorrectos según el perfil.
- **Aceleración por hardware:** no verificable aquí (sin GPU). En Windows con OpenGL, mpv suele
  usar modos con copia.
- **PiP:** no hay PiP del sistema; se ofrecerá un minirreproductor siempre encima, que algunos
  compositores (Wayland) pueden ignorar.
- **Windows y macOS:** no verificables aquí.
- **Audio:** sin tarjeta de sonido; salida multicanal y *passthrough* no verificables.
- **Gestos táctiles:** sin pantalla táctil.
- **Subtítulos en línea:** requieren cuenta y clave de un proveedor; fuera del primer alcance.
- **Contenido con DRM** y *casting* (Chromecast, DLNA, AirPlay): fuera de alcance.

## 8. Plan de implementación

| Fase | Entrega | Se da por buena cuando |
|---|---|---|
| 1 | estructura, tema claro/oscuro/sistema, componentes, navegación | la app arranca y cada sección se muestra sin errores QML |
| 2 | superficie de vídeo, controles, velocidad, volumen, pantalla completa, info técnica | prueba automática con píxeles y propiedades reales del motor |
| 3 | galería, visor con zoom/rotación, EXIF, diapositivas | abre cada formato declarado; archivo corrupto no rompe nada |
| 4 | SQLite, escaneo, miniaturas, favoritos, historial, búsqueda | los datos sobreviven a un reinicio; altas y bajas detectadas |
| 5 | subtítulos, pistas, ecualizador, listas, edición, atajos, gestos | cada control cambia el estado real del motor o del archivo de copia |
| 6 | rendimiento y memoria medidos con biblioteca grande | 10 000 elementos consultables sin pausas perceptibles |
| 7 | auditoría, revisión independiente, documentación | pruebas en verde y limitaciones documentadas |

## 9. Riesgos principales

| Riesgo | Mitigación |
|---|---|
| Integración OpenGL en otras GPU/SO | contexto aislado; prueba de píxeles; mensaje claro si falla |
| Bucle de render `basic`: interfaz y vídeo comparten hilo | nada lento en ese hilo; escaneo y miniaturas aparte |
| Alcance muy grande | fases con pruebas; lo no terminado no aparece en la interfaz |
| Pérdida de archivos | borrar = enviar a la papelera y confirmar; nunca sobrescribir sin permiso |
| Archivos corruptos o maliciosos | errores capturados; límite de píxeles; mpv sin scripts ni configuración externa; dependencias actualizadas |
| Listas M3U con contenido remoto o rutas inesperadas | solo rutas locales con extensiones multimedia |

## 10. Criterios de prueba

- **Unitarias:** formatos, ajustes, base de datos, escáner, cola, M3U, operaciones de archivo,
  edición de imágenes, metadatos.
- **Integración con libmpv real:** carga, pausa, búsqueda, velocidad, pistas, subtítulos,
  reanudación, archivo corrupto.
- **Interfaz (X virtual):** arranque sin avisos QML, navegación, vídeo visible (píxeles),
  atajos, persistencia tras reiniciar.
- **Visual:** capturas de cada pantalla en tema claro y oscuro, revisadas una a una.
- **Manual, pendiente de tu equipo:** audio real, aceleración por hardware, HDR, táctil,
  Windows/macOS.
