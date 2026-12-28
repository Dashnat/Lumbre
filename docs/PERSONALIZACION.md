# Personalización y diseño

## Lo que se puede elegir (Configuración)

| Opción | Qué hace |
|---|---|
| Estilo | **Sala de cine** (el de siempre), **Carbón** (gris neutro, esquinas rectas) y **Celular** (negro puro o blanco, muy redondeado). Cada uno en oscuro y claro |
| Color | Ámbar, menta, cielo, lavanda, rosa o lima. No hay rojo: se guarda para borrar |
| Pantalla de las canciones | Clásica o **Tipo celular**: carátula grande, fondo desenfocado y controles al centro |
| Animaciones | Se pueden apagar |
| Inicio | Ocultar y ordenar cada bloque |
| Menú de la izquierda | Ocultar y ordenar cada apartado (Inicio y Configuración siempre están) |
| Volver al aspecto original | Deshace todo lo anterior |

## Movimiento

- La miniatura crece hasta el vídeo, la canción o la foto que abres; al salir se encoge hasta la
  barra de abajo (o hasta su tarjeta, en las fotos).
- Cada apartado, carpeta o lista entra deslizándose.
- La llama y el nombre se encienden al abrir la app y al pasar el ratón, y llevan a Inicio.

Con las animaciones apagadas nada de esto ocurre.

## Temas (apartado «Temas» del menú)

Cada uno se ve en su vista previa antes de elegirlo. Todo está dibujado dentro de la app: no hay
imágenes ni código de nadie.

**Para toda la app.** Cambian colores, ponen un fondo con movimiento y entran con un barrido de
color.

| Tema | Fondo |
|---|---|
| Lumbre clásico | Ninguno: el de siempre |
| Aurora boreal | Auroras que se mecen y estrellas |
| Atardecer synthwave | Sol de rayas, montañas y suelo de neón que avanza |
| Bosque jade | Árboles, luciérnagas y hojas que caen |
| Nebulosa violeta | Nubes de color y una galaxia que gira |
| Luz de día | Claro, con sol y colinas suaves |

**Pantalla de las canciones.** Además de Clásica y Tipo celular: Tocadiscos, Estuche (con Chispa,
la llamita con audífonos), Burbuja, Algodón, Bolsillo, Imprenta, Bitácora lunar y Portada. Cada
uno tiene todos los botones. Los vídeos no cambian.

Gasto medido con la ventana visible: un fondo en movimiento usa entre 8 y 9 % de un núcleo del
procesador, a 25 cuadros por segundo. Sin tema, o con las animaciones apagadas, casi cero. Se
detiene al ver un vídeo o una foto y al minimizar.

No hay onda de sonido en la barra de abajo: tendría que ser falsa (la app no analiza el audio) o
exigir ese análisis.

## Límites

- Las animaciones se han probado en que no dan errores y en que todo sigue funcionando; las
  capturas son imágenes quietas, así que **el movimiento hay que juzgarlo a ojo**.
- «Deshacer» solo existe para quitar de una lista. Lo enviado a la papelera se recupera desde la
  papelera de Windows.
- Los temas de canción son solo de la pantalla de una canción; el minirreproductor no cambia.
- En los temas de canción no hay «tiempo total», solo lo que falta.
- Si con un fondo puesto se cambia a mano entre claro y oscuro en Configuración, el fondo se apaga
  mucho para que las letras se sigan leyendo.
- La búsqueda aproximada admite una o dos letras mal en palabras de cuatro o más; los números
  deben ser exactos.

## Fallos conocidos de las pruebas en Windows

- `test_processing_flip_aspect_and_info` falla en una computadora con tarjeta gráfica: su última
  línea espera « Aceleración por hardware: No ». La app informa bien.
- `test_unsaved_edits_are_never_dropped_silently` falla a veces con la computadora en uso (una
  tecla se pierde). Lo más probable es que la ventana de prueba pierda el foco, pero **no está
  demostrado**.
- Sin comprobar: pantalla táctil, celular y Linux con estos cambios.
