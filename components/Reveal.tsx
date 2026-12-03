'use client';

import { motion } from 'framer-motion';

export default function Reveal({ children, className, delay = 0, ariaLabel, immediate = false }: { children: React.ReactNode; className?: string; delay?: number; ariaLabel?: string; immediate?: boolean }) {
  // Entrada inmediata (hero): animación CSS, visible aunque JS tarde en cargar.
  if (immediate) {
    return <div className={`${className ?? ''} reveal-now`} aria-label={ariaLabel} style={{ animationDelay: `${delay}s` }}>{children}</div>;
  }
  return (
    <motion.div
      className={className}
      aria-label={ariaLabel}
      initial={{ opacity: 0, y: 28, filter: 'blur(6px)' }}
      whileInView={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
      viewport={{ once: true, margin: '0px 0px -60px 0px' }}
      transition={{ duration: 0.8, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}
