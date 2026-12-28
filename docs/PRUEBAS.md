# Pruebas

```bash
sudo apt install xvfb ffmpeg libgl1-mesa-dri
pip install -e '.[dev]'
xvfb-run -a -s "-screen 0 1600x1000x24" python -m pytest
```

`ffmpeg` genera los medios de prueba; la aplicación no lo necesita. El audio se envía a una salida
nula. Sin pantalla, las pruebas de interfaz se omiten; sin `ffmpeg`, las que necesitan vídeo.

| Archivo | Qué cubre |
|---|---|
| `test_core.py`, `test_library.py` | formatos, ajustes, base de datos, escáner, miniaturas |
| `test_images.py` | cada formato, archivos corruptos, EXIF, edición, RAW |
| `test_services.py` | renombrar, copiar, mover, papelera, M3U |
| `test_player.py` | cola y motor libmpv real |
| `test_app.py`, `test_app_features.py` | la aplicación entera, con teclado, ratón y toques simulados; comprueban píxeles, estado del motor y archivos |
| `test_regressions.py` | un caso por cada fallo que halló la revisión independiente |
| `test_media_features.py` | música, carátulas, carpetas, listas, pausa al volver, repetir y guardar ajustes en un vídeo |

## Lo que hay que probar a mano en tu equipo

1. Que se oye, y cambiar de pista de audio y de salida.
2. Un vídeo 4K: mira **Información técnica → Aceleración por hardware** y los fotogramas
   descartados.
3. Un vídeo HDR: los colores deben verse naturales en una pantalla SDR.
4. Fotos RAW de tu cámara y fotos HEIC de tu móvil.
5. Gestos, si tienes pantalla táctil.
6. Enviar un archivo a la papelera y recuperarlo.
7. Cambiar el brillo de un vídeo tuyo, **Crear una copia** y ver que se reproduce bien.
8. En Windows o macOS, todo lo anterior.
