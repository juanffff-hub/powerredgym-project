# Demostraciones realistas de Power Red Gym

Esta carpeta genera la segunda versión de los 15 videos del catálogo. Reemplaza el maniquí de piezas primitivas por un atleta humano con anatomía, piel, rostro, pelo y manos articuladas. También reemplaza el equipo esquemático por máquinas y pesos con proporciones y materiales reales. Los videos que usa el sitio están en [public/videos](../../../public/videos/). La versión anterior está respaldada en [videos-v1](../videos-v1/).

Cada video dura 16 segundos, en vertical a 720 × 1280 y 24 fps. La estructura no cambia: una repetición guiada de 10 segundos con *Preparación*, *Movimiento* y *Control*, y después dos repeticiones a ritmo normal. La plancha mantiene la postura durante la segunda fase.

## Qué cambió respecto a la versión 1

| Aspecto | Versión 1 | Versión realista |
| --- | --- | --- |
| Cuerpo | Cápsulas y esferas sin manos reales | Malla humana anatómica de MakeHuman (hombre de 1,80 m, musculatura alta y poca grasa) con 163 huesos |
| Apariencia | Gris titanio | Piel con textura, subsuperficie y poros, ojos, cejas, pestañas, pelo, short deportivo y zapatillas sin marcas |
| Agarres | Mano rígida pegada al mango | Los dedos envuelven el mango falange por falange según su diámetro y el pulgar lo cierra por el lado opuesto |
| Pronación | Sin torsión | Torsión repartida entre brazo, antebrazo y muñeca, sin deformación en la muñeca |
| Movimiento | Articulaciones sueltas | Cinemática con columna de 5 vértebras, cuello de 3 segmentos, clavículas, respiración y parpadeo |
| Contactos | Aproximados | Se miden en cada escena. Barra sobre el pecho, cuerpo sobre los tapizados (±1 cm), pies en el suelo y en la plataforma |
| Equipo | Bloques negros | Barra olímpica moleteada, discos torneados, mancuernas hexagonales, torres con placas, poleas, cables y tapizados |
| Render | EEVEE, 540 × 960 | EEVEE, 720 × 1280, estudio con piso de caucho y luz de marca (Cycles opcional) |

El rojo sigue marcando el grupo muscular. Ahora se ve como un brillo sobre la piel y se intensifica con la contracción.

## Revisión de movimiento y equipo

- **Copa y jalón.** Se rehízo el arco de la mancuerna detrás de la cabeza y se ajustaron los hombros y el encuadre del jalón. [Copa sentada](https://www.puregym.com/exercises/arms-and-shoulders/tricep-extension/overhead-tricep-extension/) · [Jalón al pecho](https://www.puregym.com/exercises/back/lat-exercises/lat-pulldown/)
- **Peso muerto y sentadilla.** Se corrigió el recorrido de las barras. El peso muerto muestra el agarre supino de ambas manos pedido por el gimnasio. La sentadilla apoya la barra en el trapecio alto y mantiene su trayectoria sobre el mediopié. [Peso muerto convencional](https://www.nasm.org/resource-center/exercise-library/barbell-deadlift) · [Sentadilla con barra alta](https://www.nsca.com/contentassets/de9aebfe7a7340b69217b99bb13862a7/basics_of_strength_and_conditioning_manual.pdf#page=49)
- **Elevación de piernas y plancha.** La elevación sitúa las manos debajo de los glúteos. La plancha sostiene el cuerpo en antebrazos y puntas de los pies, sobre una colchoneta más larga. [Elevación de piernas](https://barbell-logic.com/lying-leg-raise-gym-shorts-how-to/) · [Plancha sobre antebrazos](https://www.puregym.com/exercises/abs/planks/#how-to-do-forearm-plank)
- **Prensa e inclinado.** Se modelaron a partir de las fotos aportadas por el gimnasio. La prensa usa una plataforma negra estriada, palancas de seguridad rojas y carga lateral. El inclinado usa un banco rojo con tapizado negro, un bastidor negro y discos con ventanas de agarre.

## Archivos

- [humano.py](humano.py) construye [humano/atleta.blend](humano/) desde archivos de datos de MakeHuman. Incluye la malla base, la morfología, el esqueleto, los pesos, los proxies, el short y las máscaras musculares. No ejecuta código de terceros.
- [esqueleto.py](esqueleto.py) es el solver de poses. Resuelve la cinemática de brazos y piernas, la columna, la torsión del antebrazo y el envolvimiento de los dedos.
- [equipo.py](equipo.py) contiene los materiales y la geometría del equipo.
- [ejercicios.py](ejercicios.py) define la biomecánica, el equipo, la cámara y los textos de cada ficha.
- [escena.py](escena.py) arma el estudio, la cámara, los rótulos y el resaltado muscular, hace la verificación y renderiza.
- [blender](blender/) guarda las escenas editables y [capturas](capturas/) las tomas de revisión.

## Regenerar

Se necesita Blender 5.0.1. Los comandos se ejecutan desde la raíz del proyecto.

**1. Atleta (solo si se cambia su aspecto).** Descargar y descomprimir estos paquetes en una carpeta fuera del proyecto:

- [MPFB 2.0.18](https://extensions.blender.org/add-ons/mpfb/). Solo se usa su carpeta `data`: malla base, targets, esqueletos y pesos.
- [MakeHuman system assets (CC0)](http://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip). Aporta piel, ojos, cejas, pestañas, pelo y la geometría de las zapatillas.

~~~powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.0/blender.exe'
& $blender -b --python media/catalogo/realista/humano.py -- <ruta>/mpfb/data <ruta>/makehuman_system_assets
~~~

**2. Revisar un ejercicio.** Estos comandos generan capturas en *capturas* e imprimen la verificación: el desvío de las muñecas y la separación entre el cuerpo y cada tapizado, donde un valor negativo indica que el cuerpo se hunde. `--camera=az,el,lente` prueba otro ángulo y `--zoom=cx,cy,cz,tx,ty,tz,lente` hace un primer plano.

~~~powershell
& $blender -b --python media/catalogo/realista/escena.py -- stills press-banca --frames 21,116,272
~~~

**3. Producir el video.** `video` guarda la escena editable y la portada, y renderiza el MP4 H.264 directamente en public/videos. Usa EEVEE, el motor rápido de la versión 1, y tarda unos 3 a 5 minutos por ejercicio. Se pueden lanzar 3 procesos en paralelo, porque el cuello de botella es la CPU. Para un acabado con iluminación física hay que definir `PRG_MOTOR=CYCLES` y usar `render` y `encode`. Ese camino guarda los PNG en la carpeta temporal y se puede reanudar, pero tarda unos 8 minutos por ejercicio.

~~~powershell
& $blender -b --python media/catalogo/realista/escena.py -- video press-banca
~~~

**4. Verificar en el navegador.** Con el sitio en marcha, ejecutar [verificar-catalogo.cjs](../verificar-catalogo.cjs). Comprueba 720 × 1280, 16 segundos y la reproducción en escritorio y en móvil.

## Licencias y marcas

La malla base, los targets, los esqueletos y los pesos de MakeHuman y los *system assets* tienen licencia CC0. El código de MPFB es GPL y no se usa ni se distribuye. La textura original de las zapatillas incluía logotipos de marcas reales, así que se reemplazó por un material propio sin marcas. Las referencias de movimiento son las mismas de la [versión 1](../README.md#referencias-de-movimiento).
