# Power Red Gym

Guía de ejercicios en español para Power Red Gym, en Atanasio Girardot. La web reúne un catálogo de 15 ejercicios, demostraciones 3D y alternativas para cuando una máquina está ocupada. También incluye las fotos, los horarios y los canales de contacto del gimnasio.

[Ver el sitio en producción](https://powerredgym-project.vercel.app/)

## Ejecutar en local

Se necesita Node.js 20.9 o posterior y npm. Desde la raíz del repositorio, instala las dependencias y arranca el servidor de desarrollo:

```sh
npm ci
npm run dev
```

Abre [localhost:3000](http://localhost:3000/) para ver la página.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/` | Portada, catálogo y fichas de ejercicios en Next.js App Router. |
| `components/` | Navegación, búsqueda, tarjetas y elementos de la marca. |
| [`data/ejercicios.ts`](data/ejercicios.ts) | Nombres, categorías, equipo, instrucciones, medios y alternativas. |
| `public/fotos-gym/` | Fotografías del gimnasio usadas como fondos de la web. |
| `public/miniaturas/` y `public/videos/` | Fotogramas de las tarjetas, portadas y videos que reproduce la web. |
| [`media/catalogo/realista/`](media/catalogo/realista/README.md) | Escenas de Blender, scripts, referencias y pasos para volver a renderizar las demostraciones. |

La interfaz utiliza Next.js, React, TypeScript, Tailwind CSS y Framer Motion. El catálogo se lee desde un archivo local y las páginas se generan estáticamente.

## Compilar y publicar

```sh
npm run build
```

La compilación genera el sitio estático en `out/`, con las fichas, los estilos y los medios listos para servir. Vercel aloja el sitio de producción y GitHub contiene el código fuente y los archivos del proyecto.

Cuando cambies un ejercicio, actualiza su ficha en `data/ejercicios.ts` y revisa que su video, portada y miniatura correspondan a la misma demostración. Después de verificar el cambio, regístralo en un commit y súbelo al repositorio de Power Red Gym.
