# Decisiones técnicas

La comparación de motores y de tecnología de interfaz está en [FASE_0.md](FASE_0.md). Aquí se
recogen las decisiones tomadas al construir, con lo que las provocó.

| Decisión | Motivo observado | Coste |
|---|---|---|
| El vídeo se dibuja **debajo** de la escena QML, no en un `QQuickFramebufferObject` | ese elemento provocaba un *segfault* en PySide6 | `VideoSurface` gestiona OpenGL a mano |
| libmpv usa un **contexto OpenGL propio** que comparte texturas con Qt | compartiendo el contexto de Qt los colores salían magenta | un cambio de contexto por fotograma |
| Bucle de render `basic` | con el bucle multihilo la prueba de concepto se bloqueaba | interfaz y vídeo comparten hilo |
| Las cargas esperan a que exista el contexto de render | abrir antes hacía que mpv desactivara el vídeo | — |
| El estado de pausa se consulta al cargar cada archivo | mpv solo avisa de cambios, y empezar reproduciendo no cambia nada: la interfaz creía estar en pausa | — |
| Fuentes como instancias estáticas | las versiones variables solo mostraban un grosor | más archivos `.ttf` |
| Qt Quick con estilo `Basic` y componentes propios | identidad visual igual en todos los sistemas | los componentes hay que mantenerlos |
| Miniaturas con libmpv | evita exigir `ffmpeg` | — |
| Los gestos usan *pointer handlers*, no `MouseArea` | un `MouseArea` recibe también el ratón que Qt fabrica a partir del toque: un toque pausaba y un doble toque además cambiaba a pantalla completa | — |
| Las listas se actualizan fila a fila, salvo cambios muy dispersos | recargar el modelo devolvía la vista arriba tras marcar un favorito | código de comparación en `models.py` |
| La página de biblioteca sigue viva bajo el reproductor y el visor | al volver se había perdido el punto de la lista | algo más de memoria |
| Los selectores de archivo son los de Qt | usan el nativo si el sistema lo ofrece; si no, uno de Qt en una ventana aparte, traducido | en Linux sin portal se ve distinto al resto |

## Identidad visual

Azul tinta con ámbar de tungsteno en oscuro; papel frío en claro. Figtree para la interfaz,
Bricolage Grotesque para títulos, iconos Lucide. El único adorno es el punto de brasa que marca
la posición en la línea de tiempo.
