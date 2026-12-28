# Arquitectura

```
┌──────────────────────── Interfaz (ui/qml) ──────────────────────┐
│ Main.qml · pages/ · components/ · theme/                        │
└───────────────▲─────────────────────────────▲───────────────────┘
                │ propiedades, señales, slots │
┌───────────────┴──────── Controladores (ui/*.py) ────────────────┐
│ app · library · player · viewer · settings · models · providers │
└──────▲───────────────▲────────────────▲────────────────▲────────┘
       │               │                │                │
    player/         library/          images/         services/
    libmpv, cola    escáner,          carga, EXIF,    archivos, M3U
    superficie      miniaturas        edición
       └───────────────┴───────┬────────┴────────────────┘
                   core/ (rutas, ajustes, formatos) · db/ (SQLite)
```

## Módulos

| Ruta (`src/lumbre/`) | Responsabilidad |
|---|---|
| `app.py` | arranque, ensamblado de piezas y orden de cierre |
| `core/` | formatos admitidos, rutas de usuario, ajustes tipados, texto |
| `db/database.py` | esquema y todas las consultas SQL |
| `library/scanner.py` | recorre carpetas; detecta altas, cambios y bajas |
| `library/thumbnails.py` | miniaturas en disco, en dos hilos con prioridad |
| `player/engine.py` | envoltura de una instancia de libmpv (sin Qt) |
| `player/playqueue.py` | cola: anterior, siguiente, repetir, aleatorio |
| `player/surface.py` | dibuja el vídeo debajo de la escena QML |
| `images/` | decodificar, leer metadatos, editar sin tocar el original |
| `services/` | renombrar, copiar, mover, papelera, mostrar; listas M3U y `.lumbre`; guardar ajustes en un vídeo y carátulas en un archivo |
| `ui/` | controladores que QML consume, y el propio QML |

Regla: `core`, `db`, `library`, `images`, `services` y `player/engine.py` no conocen QML. QML no
ejecuta SQL ni toca archivos; pide las cosas a un controlador.

## Motores

| Tarea | Motor |
|---|---|
| Vídeo, audio, subtítulos | libmpv (FFmpeg + libass) |
| Miniaturas y vista previa de vídeo | una segunda instancia de libmpv sin salida (no hace falta el binario `ffmpeg`) |
| Imágenes | Pillow; pillow-heif (HEIC, AVIF); rawpy/LibRaw (RAW); Qt (SVG) |
| Edición | Pillow + numpy |

## Hilos

- **Interfaz:** Qt y el render de vídeo (bucle `basic`). Nada lento aquí.
- **mpv:** sus propios hilos; los avisos llegan a la interfaz por señales encoladas.
- **Escaneo, miniaturas, vista previa, decodificación de fotos:** hilos aparte. Los que usan la
  base de datos abren su propia conexión SQLite (modo WAL).
- **Copiar y mover:** un hilo por operación; la base de datos se actualiza al terminar, en el hilo
  de la interfaz.

## Persistencia

SQLite con las tablas `folders`, `media`, `playback`, `history`, `playlists`, `playlist_items`,
`covers`, `file_prefs` (lo cambiado en cada archivo) y `settings`. Un valor de ajuste dañado se sustituye por el predeterminado al leerlo. Las
miniaturas se nombran a partir de ruta, fecha y tamaño del archivo, de modo que un archivo
modificado genera otra.

## Seguridad

- libmpv arranca sin scripts, sin configuración del usuario, sin `ytdl`, sin referencias a otros
  archivos dentro de los medios y sin cargar audio externo automáticamente.
- Las listas M3U solo aportan archivos locales con extensión multimedia.
- Las imágenes tienen un límite de 150 megapíxeles.
- Renombrar, copiar y mover no sobrescriben ni siguen enlaces simbólicos para pisar su destino;
  una copia se escribe con un nombre temporal hasta estar completa. Borrar significa enviar a la
  papelera, con confirmación. La edición guarda siempre un archivo nuevo, creado en modo exclusivo.
- Una base de datos dañada se aparta con otro nombre (no se borra) y se crea una nueva.
