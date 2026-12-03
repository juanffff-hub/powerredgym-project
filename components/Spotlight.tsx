'use client';

import { useEffect } from 'react';

// Luz que sigue al cursor dentro de las tarjetas (usa --mx / --my en CSS).
const SELECTOR = '.exercise-card, .muscle-button, .info-card, .substitute-card, .hero-stat, .class-banner';

export default function Spotlight() {
  useEffect(() => {
    if (!window.matchMedia('(hover: hover)').matches) return;
    function onMove(event: PointerEvent) {
      const target = (event.target as Element | null)?.closest<HTMLElement>(SELECTOR);
      if (!target) return;
      const rect = target.getBoundingClientRect();
      target.style.setProperty('--mx', `${event.clientX - rect.left}px`);
      target.style.setProperty('--my', `${event.clientY - rect.top}px`);
    }
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, []);
  return null;
}
