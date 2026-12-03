import { ArrowLeft, ArrowUpRight, Check, Play, ShieldCheck } from 'lucide-react';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ejercicios, getEjercicio } from '@/data/ejercicios';

const pasosGenerales = [
  { titulo: 'Prepara', indicacion: 'Ajusta la posición y el peso antes de iniciar. Mantén el abdomen activo.' },
  { titulo: 'Ejecuta', indicacion: 'Haz el recorrido completo con un tempo controlado, sin usar impulso.' },
  { titulo: 'Respira', indicacion: 'Exhala en el esfuerzo y vuelve lento a la posición inicial.' },
];

export function generateStaticParams() {
  return ejercicios.map((ejercicio) => ({ slug: ejercicio.slug }));
}

export default async function ExerciseDetail({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const ejercicio = getEjercicio(slug);
  if (!ejercicio) notFound();

  const sustitutos = ejercicio.sustitutos.map((item) => getEjercicio(item)).filter(Boolean);
  return (
    <main className="page-main">
      <section className="detail-page shell">
        <Link className="back-link" href="/ejercicios"><ArrowLeft size={16} /> Volver al menú de ejercicios</Link>
        <div className="detail-layout">
          <div className="detail-intro">
            <span className="eyebrow-small">{ejercicio.categoria} / {ejercicio.equipo}</span>
            <h1>{ejercicio.nombre}</h1>
            <p className="lead">{ejercicio.descripcion}</p>
            <div className="detail-meta"><span className="meta-chip"><ShieldCheck size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} /> Técnica guiada</span><span className="meta-chip">{ejercicio.equipo}</span></div>
          </div>
          <div className="video-column">
            <div className="video-frame" aria-label={`Video demostrativo de ${ejercicio.nombre}`}>
              {ejercicio.videoUrl ? (
                <video
                  aria-label={`Demostración de ${ejercicio.nombre}`}
                  controls
                  playsInline
                  preload="metadata"
                  poster={ejercicio.videoPoster}
                  src={ejercicio.videoUrl}
                />
              ) : <div className="video-placeholder"><div className="play-icon"><Play size={23} fill="white" /></div><strong>Video próximamente</strong><span>Demostración vertical 9:16</span></div>}
            </div>
          </div>
          <div className="steps">
            <h2>Cómo hacerlo</h2>
            <div className="step-list timeline">
              {(ejercicio.pasos ?? pasosGenerales).map(({ titulo, indicacion }, index) => (
                <div className="step" key={titulo}>
                  <span className="step-number">{String(index + 1).padStart(2, '0')}</span>
                  <p><strong>{titulo}.</strong> {indicacion}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
        <section className="substitute-section">
          <h2>¿Equipo ocupado? Prueba estas alternativas</h2>
          <p>El estímulo puede continuar. Elige un movimiento parecido y mantén tu sesión en marcha.</p>
          {sustitutos.length > 0 ? <div className="substitute-grid">{sustitutos.map((sustituto) => sustituto && <Link className="substitute-card" key={sustituto.slug} href={`/ejercicio/${sustituto.slug}`}><div><span>{sustituto.categoria} · {sustituto.equipo}</span><strong>{sustituto.nombre}</strong></div><ArrowUpRight size={18} /></Link>)}</div> : <div className="no-substitutes"><Check size={16} style={{ verticalAlign: 'middle', marginRight: 7 }} /> Consulta al entrenador para más opciones.</div>}
        </section>
      </section>
    </main>
  );
}
