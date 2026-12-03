import Image from 'next/image';
import Link from 'next/link';
import { ArrowUpRight } from 'lucide-react';
import MuscleIcon from '@/components/MuscleIcon';
import type { Ejercicio } from '@/data/ejercicios';

const categoryClass: Record<string, string> = {
  Pecho: 'category-red', Espalda: 'category-blue', Pierna: 'category-yellow', Abdomen: 'category-purple',
  Bíceps: 'category-green', Tríceps: 'category-orange', Glúteos: 'category-pink', Pantorrilla: 'category-cyan', Hombro: 'category-silver',
};

export default function ExerciseCard({ ejercicio, featured = false }: { ejercicio: Ejercicio; featured?: boolean }) {
  const category = categoryClass[ejercicio.categoria] ?? 'category-red';
  return (
    <Link href={`/ejercicio/${ejercicio.slug}`} className={`exercise-card ${featured ? 'featured-card' : ''}`}>
      <div className={`exercise-card-art ${category} ${ejercicio.miniatura ? 'exercise-card-art--thumbnail' : ''}`}>
        {ejercicio.miniatura ? (
          <Image
            className="exercise-card-thumbnail"
            src={ejercicio.miniatura}
            alt=""
            width={600}
            height={618}
          />
        ) : (
          <>
            <span className="art-grid" />
            <span className="exercise-card-muscle"><MuscleIcon categoria={ejercicio.categoria} /></span>
          </>
        )}
        <span className="art-label">{ejercicio.equipo}</span>
        <span className="card-arrow" aria-hidden="true"><ArrowUpRight size={18} /></span>
      </div>
      <div className="exercise-card-body">
        <span className="eyebrow-small">{ejercicio.categoria}</span>
        <h3>{ejercicio.nombre}</h3>
        <p>{ejercicio.descripcion}</p>
        <span className="card-link">Ver técnica <ArrowUpRight size={14} /></span>
      </div>
    </Link>
  );
}
