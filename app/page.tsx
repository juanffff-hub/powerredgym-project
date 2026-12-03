import { Dumbbell, MapPin, Timer } from 'lucide-react';
import { FaInstagram, FaWhatsapp } from 'react-icons/fa6';
import Image from 'next/image';
import Link from 'next/link';
import SectionTitle from '@/components/SectionTitle';
import ExerciseCard from '@/components/ExerciseCard';
import Reveal from '@/components/Reveal';
import PowerRedLogo from '@/components/PowerRedLogo';
import MuscleIcon from '@/components/MuscleIcon';
import Marquee from '@/components/Marquee';
import CountUp from '@/components/CountUp';
import PowerRedWordmark from '@/components/PowerRedWordmark';
import { categorias, ejercicios } from '@/data/ejercicios';

export default function Home() {
  const featured = ejercicios.slice(0, 3);
  return (
    <main className="page-main">
      <section className="hero-section">
        <div className="home-backdrop home-backdrop--hero" aria-hidden="true">
          <Image
            src="/fotos-gym/sala-de-fuerza.jpg"
            alt=""
            fill
            sizes="(max-width: 900px) 100vw, 76vw"
            loading="eager"
            fetchPriority="high"
          />
        </div>
        <div className="shell hero-layout">
          <Reveal className="hero-copy" immediate>
            <span className="eyebrow">Tu guía de entrenamiento</span>
            <h1><span className="h1-solid">Entrena.</span><span className="h1-accent">Rompe</span><span className="h1-outline">límites.</span></h1>
            <p>Encuentra el ejercicio, entiende la técnica y sigue avanzando. La guía rápida de Power Red Gym está a un escaneo de distancia.</p>
            <div className="hero-actions">
              <Link href="/ejercicios" className="btn btn-primary">Ver ejercicios <Dumbbell size={16} /></Link>
              <a href="#gimnasio" className="btn btn-outline">Conoce el gym</a>
            </div>
            <div className="hero-stats">
              <div className="hero-stat"><CountUp to={ejercicios.length} pad={2} /><span>Ejercicios</span></div>
              <div className="hero-stat"><CountUp to={categorias.length} pad={2} /><span>Grupos musculares</span></div>
              <div className="hero-stat"><CountUp to={100} suffix="%" /><span>Técnica</span></div>
            </div>
          </Reveal>
          <Reveal className="hero-art" immediate delay={0.12}>
            <div className="hero-emblem"><PowerRedLogo className="hero-logo" /></div>
            <div className="hero-badge"><b>EST. 2026</b><br />ATANASIO GIRARDOT</div>
          </Reveal>
        </div>
      </section>

      <Marquee />

      <section className="section section-dark" id="grupos">
        <div className="home-backdrop home-backdrop--training" aria-hidden="true">
          <Image src="/fotos-gym/prensa-de-pierna.jpg" alt="" fill sizes="(max-width: 900px) 100vw, 68vw" />
        </div>
        <div className="shell">
          <Reveal><SectionTitle eyebrow="Elige tu enfoque" title="¿Qué entrenamos hoy?" copy="Filtra por grupo muscular y encuentra tu próximo movimiento. Cada repetición cuenta." /></Reveal>
          <div className="muscle-grid">
            {categorias.map((categoria) => (
              <Link key={categoria} href={`/ejercicios?categoria=${encodeURIComponent(categoria)}`} className="muscle-button">
                <span className="muscle-icon"><MuscleIcon categoria={categoria} /></span>
                <span className="muscle-name">{categoria}</span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="section">
        <div className="shell">
          <Reveal className="class-banner">
            <div><span className="eyebrow-small">Todos los jueves</span><h3>Clase funcional</h3><p>Entrena en comunidad. Sube el ritmo y sal más fuerte.</p></div>
            <div className="class-time"><strong>7:00 PM</strong><span>Te esperamos</span></div>
          </Reveal>
          <Reveal className="section-title section-title-spaced">
            <span className="eyebrow">Para empezar</span>
            <h2>Los más buscados</h2>
          </Reveal>
          <div className="listing-grid" style={{ padding: 0 }}>
            {featured.map((ejercicio) => <ExerciseCard key={ejercicio.slug} ejercicio={ejercicio} featured />)}
          </div>
        </div>
      </section>

      <section className="section section-dark" id="gimnasio">
        <div className="home-backdrop home-backdrop--visit" aria-hidden="true">
          <Image src="/fotos-gym/recepcion.jpg" alt="" fill sizes="(max-width: 900px) 100vw, 68vw" />
        </div>
        <div className="shell">
          <Reveal><SectionTitle eyebrow="Estamos para ayudarte" title="Power Red Gym" copy="Un espacio para entrenar con intención, cerca de ti." /></Reveal>
          <div className="info-grid">
            <div className="info-card"><MapPin size={22} /><h3>Encuéntranos</h3><p>Cl. 36 # 12-28<br />Atanasio Girardot</p></div>
            <div className="info-card"><Timer size={22} /><h3>Horarios</h3><div className="hours-list"><div className="hours-row"><span>Lunes a viernes</span><strong><span>5:20 am – 1:00 pm</span><span>4:00 pm – 9:30 pm</span></strong></div><div className="hours-row"><span>Sábado</span><strong>8:00 am – 1:00 pm</strong></div><div className="hours-row"><span>Domingo</span><strong className="hours-closed">Cerrado</strong></div><div className="hours-row"><span>Festivos</span><strong>9:00 am – 1:00 pm</strong></div></div></div>
            <div className="info-card social-card"><FaWhatsapp className="social-card-icon whatsapp-brand" /><h3>Conecta con nosotros</h3><div className="social-links"><a className="social-link whatsapp-link" href="https://wa.me/573013173888"><FaWhatsapp /><span><small>WhatsApp</small><strong>301 3173888</strong></span></a><a className="social-link instagram-link" href="https://instagram.com/power_redgym2026"><FaInstagram /><span><small>Instagram</small><strong>@power_redgym2026</strong></span></a></div></div>
          </div>
        </div>
      </section>
      <Marquee reverse />
      <footer className="footer"><div className="shell footer-inner"><PowerRedWordmark /><span>Entrena sin excusas. · ATANASIO GIRARDOT</span></div></footer>
    </main>
  );
}
