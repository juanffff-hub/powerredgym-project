import type { Categoria } from '@/data/ejercicios';

// Iconos originales enviados para Power Red Gym. Se sirven desde /public sin
// redibujarlos para conservar sus transparencias, proporciones y acabado rojo.
const muscleIcons: Record<Categoria, string> = {
  Pecho: '/muscle-icons/pecho-icon.png',
  Espalda: '/muscle-icons/espalda-icon.png',
  Pierna: '/muscle-icons/pierna-icon.png',
  Abdomen: '/muscle-icons/abdomen-icon.png',
  Bíceps: '/muscle-icons/biceps-icon.png',
  Tríceps: '/muscle-icons/triceps.icon.png',
  Glúteos: '/muscle-icons/gluteos-icon.png',
  Pantorrilla: '/muscle-icons/Pantorrilla-icon.png',
  Hombro: '/muscle-icons/hombro-icon.png',
};

export default function MuscleIcon({ categoria }: { categoria: Categoria }) {
  return (
    <img
      src={muscleIcons[categoria]}
      alt=""
      aria-hidden="true"
      loading="lazy"
      decoding="async"
    />
  );
}
