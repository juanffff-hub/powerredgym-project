import type { Metadata } from 'next';
import { Anton, Archivo, Chakra_Petch } from 'next/font/google';
import './globals.css';
import Header from '@/components/Header';
import ScrollProgress from '@/components/ScrollProgress';
import Spotlight from '@/components/Spotlight';

// Display: titulares gruesos estilo póster deportivo.
const displayFont = Anton({ subsets: ['latin'], display: 'swap', weight: '400', variable: '--font-display' });
// Body: Archivo variable con eje de ancho (wdth) para subtítulos condensados.
const bodyFont = Archivo({ subsets: ['latin'], display: 'swap', axes: ['wdth'], variable: '--font-body' });
// Accent: etiquetas, botones y cifras con carácter técnico.
const accentFont = Chakra_Petch({ subsets: ['latin'], display: 'swap', weight: ['500', '600', '700'], variable: '--font-accent' });

export const metadata: Metadata = {
  title: 'Power Red Gym | Entrena sin excusas',
  description: 'Guía rápida de ejercicios y alternativas del Power Red Gym.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es" className={`${bodyFont.variable} ${displayFont.variable} ${accentFont.variable}`}>
      <body>
        <ScrollProgress />
        <Spotlight />
        <div className="ambient" aria-hidden="true"><span /><span /><span /></div>
        <Header />
        {children}
      </body>
    </html>
  );
}
