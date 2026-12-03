# Piloto 3D de press banca

Este directorio conserva el piloto original y sus referencias. El maniquí compartido, la escena y los comandos que generan el press banca actual están en el [catálogo de demostraciones](../catalogo/README.md).

La ficha [Press banca](http://127.0.0.1:3000/ejercicio/press-banca/) corresponde al press con barra libre sobre un banco plano. El clip dura 16 segundos. Primero muestra una repetición lenta con instrucciones. Desde el segundo 10 muestra dos repeticiones a ritmo normal, con descenso controlado y un empuje más rápido. El maniquí estilizado tiene un rostro esculpido, relieves de torso, ropa deportiva y brazos de malla continua. El rojo identifica la zona del pectoral mayor.

## Demostraciones de referencia

Se reprodujeron las tres demostraciones y se inspeccionaron fotogramas de sus movimientos en Edge. El maniquí, el equipo y las poses son originales. Las referencias se usaron por observación visual.

| Demostración | Ángulo | Momentos útiles |
| --- | --- | --- |
| [MIT OpenCourseWare · Weight Training](https://ocw.mit.edu/courses/pe-720-weight-training-spring-2006/pages/video/) · [Bench Press: Second View](https://archive.org/download/MITPE.720S06/bench_press_second_view-220k.mp4) | Desde los pies, casi frontal, con asistente | **00:04.89** barra arriba y agarre simétrico. **00:23.79** posición baja. **00:28.51** barra arriba y pies apoyados. |
| [FitnessScape · Half Rack Workout, fragmento de press banca](https://commons.wikimedia.org/wiki/File:Bench_press_-_exercise_demonstration_video.webm) | Tres cuartos desde los pies, más lateral | **00:02.06** brazos extendidos. **00:03.01** barra a la altura del pecho. **00:04.91** regreso arriba. |
| [Your Move · Barbell bench press](https://commons.wikimedia.org/wiki/File:Barbell_bench_press_exercise_demonstration.webm) | Tres cuartos, encuadre vertical desde los pies | **00:00.16** agarre y apoyo de ambos pies. **00:08.38** posición baja. **00:10.44** barra de nuevo arriba. |

La [guía técnica de NSCA, sección 4a](https://www.nsca.com/contentassets/116c55d64e1343d2b264e05aaf158a91/basics_of_strength_and_conditioning_manual.pdf#page=54) se usó para contrastar los cinco apoyos, el agarre cerrado y el regreso de la barra hacia los hombros después del descenso al pecho.

## Editar y exportar

1. Abrir [press-banca.blend](press-banca.blend) en Blender 5.0.1. Contiene las mallas del personaje, el banco, la barra, dos cámaras y los rótulos. Los hitos de la repetición están marcados en el Timeline. La cámara **Control · perfil** permite revisar el recorrido desde el lateral.
2. Editar las poses directamente en Blender o modificar las medidas y poses de [crear_escena.py](crear_escena.py). Cada brazo tiene dos huesos con pesos mezclados en el codo. Las manos están vinculadas a la barra y la animación graba las rotaciones del brazo a partir del agarre. Si se edita la trayectoria a mano en Blender, hay que sincronizar también las claves de los brazos. La opción *save* regenera la escena y reemplaza el archivo editable.
3. Desde la raíz del proyecto, ejecutar los comandos siguientes. El segundo procesa los 384 fotogramas de la escena guardada a 24 fps, en 720 × 1280 y H.264 sin audio. El tercero guarda la portada y las capturas de ambas fases desde el archivo editable.

~~~powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.0/blender.exe'
& $blender -b --python-exit-code 1 --python media/press-banca/crear_escena.py -- save
& $blender -b media/press-banca/press-banca.blend -a
& $blender -b --python-exit-code 1 --python media/press-banca/crear_escena.py -- stills
Move-Item -LiteralPath public/videos/press-banca-0001-0384.mp4 -Destination public/videos/press-banca.mp4 -Force
~~~

Si ya editaste la escena, empieza en el comando que carga el archivo de Blender. Las capturas de la fase guiada corresponden a **00:00.79** (inicio), **00:04.75** (parte baja) y **00:08.38** (regreso). Las capturas de la fase a ritmo normal muestran la parte baja de cada repetición en **00:11.29** y **00:14.04**. El ajuste deja aproximadamente 7 mm entre la superficie de la barra y el maniquí en la parte baja.

Para comprobar la ficha, inicia el servidor local de Next.js. [verificar-reproduccion.cjs](verificar-reproduccion.cjs) usa Playwright y guarda las capturas móviles en *capturas*. Requiere Playwright disponible en Node y un navegador Chromium. En Windows, se puede indicar el ejecutable de Edge mediante la variable *EDGE_EXECUTABLE*.

La prueba comprueba los 16 segundos completos en Edge con escritorio de 1440 × 1000 y móvil emulado de 390 × 844. Se puede pasar la URL del despliegue como argumento para comprobar la versión publicada.

## Reutilización

Se pueden reutilizar las proporciones del maniquí, las luces, el estilo de los rótulos, los ajustes verticales y el reproductor. Para otro ejercicio hay que conseguir sus referencias, cambiar el equipo y los apoyos, construir sus poses, elegir una cámara que muestre el recorrido y actualizar el resaltado muscular y las indicaciones. Hay que volver a comprobar los agarres, los contactos y las intersecciones con el equipo.

Para las siguientes fichas, la estructura es una repetición lenta con indicaciones seguida de dos repeticiones a ritmo normal. Hay que ajustar los tiempos de cada fase al movimiento. En press banca cada repetición normal dura 2,75 segundos, con 1,33 segundos de bajada y 0,83 de empuje, más las pausas de transición.
