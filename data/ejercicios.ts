export type Categoria = 'Pecho' | 'Espalda' | 'Pierna' | 'Abdomen' | 'Bíceps' | 'Tríceps' | 'Glúteos' | 'Pantorrilla' | 'Hombro';
export type Equipo = 'Máquina' | 'Peso Libre' | 'Cardio' | 'Funcional';

export type Ejercicio = {
  slug: string;
  nombre: string;
  categoria: Categoria;
  equipo: Equipo;
  descripcion: string;
  pasos?: { titulo: string; indicacion: string }[];
  videoUrl: string;
  videoPoster?: string;
  miniatura?: string;
  sustitutos: string[];
};

export const ejercicios: Ejercicio[] = [
  { slug: 'press-banca', nombre: 'Press banca', categoria: 'Pecho', equipo: 'Peso Libre', descripcion: 'Empuja la barra desde el pecho con control para construir fuerza y volumen en el pectoral.', videoUrl: '/videos/press-banca.mp4', videoPoster: '/videos/press-banca-portada.jpg', miniatura: '/miniaturas/press-banca.jpg', sustitutos: ['press-banca-inclinado', 'apertura'] },
  { slug: 'prensa-pierna', nombre: 'Prensa (Pierna)', categoria: 'Pierna', equipo: 'Máquina', descripcion: 'Trabajo guiado para cuádriceps y glúteos. Mantén la espalda apoyada durante todo el recorrido.', videoUrl: '/videos/prensa-pierna.mp4', videoPoster: '/videos/prensa-pierna-portada.jpg', miniatura: '/miniaturas/prensa-pierna.jpg', sustitutos: ['extensiones-de-piernas', 'sentadilla-libre'] },
  { slug: 'press-banca-inclinado', nombre: 'Press banca inclinado', categoria: 'Pecho', equipo: 'Peso Libre', descripcion: 'Variante inclinada que enfatiza la parte superior del pecho sin perder el control de la carga.', videoUrl: '/videos/press-banca-inclinado.mp4', videoPoster: '/videos/press-banca-inclinado-portada.jpg', miniatura: '/miniaturas/press-banca-inclinado.jpg', sustitutos: ['press-banca', 'apertura'] },
  { slug: 'copa-triceps', nombre: 'Copa (Tríceps con mancuerna)', categoria: 'Tríceps', equipo: 'Peso Libre', descripcion: 'Extensión por encima de la cabeza para activar el tríceps con una mancuerna.', videoUrl: '/videos/copa-triceps.mp4', videoPoster: '/videos/copa-triceps-portada.jpg', miniatura: '/miniaturas/copa-triceps.jpg', sustitutos: ['press-banca'] },
  {
    slug: 'apertura',
    nombre: 'Apertura con poleas',
    categoria: 'Pecho',
    equipo: 'Máquina',
    descripcion: 'De pie entre dos poleas, junta los agarres en un arco delante del pecho y vuelve a abrir los brazos con control.',
    pasos: [
      { titulo: 'Prepara', indicacion: 'Ajusta ambas poleas a la altura del pecho. Toma un agarre con cada mano y adelanta un pie.' },
      { titulo: 'Junta', indicacion: 'Acerca las manos en un arco delante del pecho. Mantén los codos ligeramente flexionados y el torso firme.' },
      { titulo: 'Regresa', indicacion: 'Abre los brazos despacio, con la misma flexión de codos y sin dejar que los cables tiren de tus hombros.' },
    ],
    videoUrl: '/videos/apertura.mp4',
    videoPoster: '/videos/apertura-portada.jpg',
    miniatura: '/miniaturas/apertura.jpg',
    sustitutos: ['press-banca', 'press-banca-inclinado'],
  },
  { slug: 'extensiones-de-piernas', nombre: 'Extensiones de piernas', categoria: 'Pierna', equipo: 'Máquina', descripcion: 'Aísla los cuádriceps con un movimiento limpio, sin despegar la cadera del asiento.', videoUrl: '/videos/extensiones-de-piernas.mp4', videoPoster: '/videos/extensiones-de-piernas-portada.jpg', miniatura: '/miniaturas/extensiones-de-piernas.jpg', sustitutos: ['prensa-pierna', 'sentadilla-libre'] },
  { slug: 'sentadilla-libre', nombre: 'Sentadilla libre', categoria: 'Pierna', equipo: 'Peso Libre', descripcion: 'La base del entrenamiento de pierna: baja con estabilidad y sube empujando el suelo.', videoUrl: '/videos/sentadilla-libre.mp4', videoPoster: '/videos/sentadilla-libre-portada.jpg', miniatura: '/miniaturas/sentadilla-libre.jpg', sustitutos: ['prensa-pierna', 'desplazamiento-mancuernas'] },
  { slug: 'jalon-al-pecho', nombre: 'Jalón al pecho', categoria: 'Espalda', equipo: 'Máquina', descripcion: 'Lleva la barra hacia el pecho iniciando el movimiento con los codos y manteniendo el torso firme.', videoUrl: '/videos/jalon-al-pecho.mp4', videoPoster: '/videos/jalon-al-pecho-portada.jpg', miniatura: '/miniaturas/jalon-al-pecho.jpg', sustitutos: ['remo-maquina', 'peso-muerto'] },
  { slug: 'remo-maquina', nombre: 'Remo', categoria: 'Espalda', equipo: 'Máquina', descripcion: 'Tira de la misma estación del jalón para construir una espalda más densa y fuerte.', videoUrl: '/videos/remo-maquina.mp4', videoPoster: '/videos/remo-maquina-portada.jpg', miniatura: '/miniaturas/remo-maquina.jpg', sustitutos: ['jalon-al-pecho', 'peso-muerto'] },
  { slug: 'peso-muerto', nombre: 'Peso muerto', categoria: 'Espalda', equipo: 'Peso Libre', descripcion: 'Bisagra de cadera para activar toda la cadena posterior. Prioriza técnica sobre peso.', videoUrl: '/videos/peso-muerto.mp4', videoPoster: '/videos/peso-muerto-portada.jpg', miniatura: '/miniaturas/peso-muerto.jpg', sustitutos: ['remo-maquina', 'sentadilla-libre'] },
  { slug: 'elevaciones-laterales', nombre: 'Elevaciones laterales', categoria: 'Hombro', equipo: 'Peso Libre', descripcion: 'Eleva los brazos hasta la línea de los hombros para dar forma al deltoide medio.', videoUrl: '/videos/elevaciones-laterales.mp4', videoPoster: '/videos/elevaciones-laterales-portada.jpg', miniatura: '/miniaturas/elevaciones-laterales.jpg', sustitutos: ['elevaciones-frontales'] },
  { slug: 'elevaciones-frontales', nombre: 'Elevaciones frontales', categoria: 'Hombro', equipo: 'Peso Libre', descripcion: 'Levanta la carga al frente con un recorrido controlado para enfocar el deltoide anterior.', videoUrl: '/videos/elevaciones-frontales.mp4', videoPoster: '/videos/elevaciones-frontales-portada.jpg', miniatura: '/miniaturas/elevaciones-frontales.jpg', sustitutos: ['elevaciones-laterales'] },
  { slug: 'elevacion-de-piernas', nombre: 'Elevación de piernas', categoria: 'Abdomen', equipo: 'Funcional', descripcion: 'Sube las piernas con el abdomen activo y evita balancearte para mantener la tensión.', videoUrl: '/videos/elevacion-de-piernas.mp4', videoPoster: '/videos/elevacion-de-piernas-portada.jpg', miniatura: '/miniaturas/elevacion-de-piernas.jpg', sustitutos: ['plancha'] },
  { slug: 'plancha', nombre: 'Plancha', categoria: 'Abdomen', equipo: 'Funcional', descripcion: 'Sostén una línea firme de hombros a talones y respira sin soltar el core.', videoUrl: '/videos/plancha.mp4', videoPoster: '/videos/plancha-portada.jpg', miniatura: '/miniaturas/plancha.jpg', sustitutos: ['elevacion-de-piernas'] },
  { slug: 'desplazamiento-mancuernas', nombre: 'Desplazamiento con mancuernas', categoria: 'Glúteos', equipo: 'Peso Libre', descripcion: 'Camina con mancuernas manteniendo el torso estable para retar piernas, glúteos y agarre.', videoUrl: '/videos/desplazamiento-mancuernas.mp4', videoPoster: '/videos/desplazamiento-mancuernas-portada.jpg', miniatura: '/miniaturas/desplazamiento-mancuernas.jpg', sustitutos: ['sentadilla-libre', 'prensa-pierna'] },
];

export const categorias: Categoria[] = ['Pecho', 'Espalda', 'Pierna', 'Abdomen', 'Bíceps', 'Tríceps', 'Glúteos', 'Pantorrilla', 'Hombro'];
export const equipos: Equipo[] = ['Máquina', 'Peso Libre', 'Cardio', 'Funcional'];

export function getEjercicio(slug: string) {
  return ejercicios.find((ejercicio) => ejercicio.slug === slug);
}
