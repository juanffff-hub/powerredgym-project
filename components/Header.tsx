'use client';

import { Home, Search, X } from 'lucide-react';
import { FormEvent, useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import PowerRedLogo from '@/components/PowerRedLogo';
import PowerRedWordmark from '@/components/PowerRedWordmark';

export default function Header() {
  const router = useRouter();
  const pathname = usePathname();
  const [query, setQuery] = useState('');
  const [mobileSearch, setMobileSearch] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    setQuery(new URLSearchParams(window.location.search).get('q') ?? '');
  }, [pathname]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = query.trim();
    router.push(trimmed ? `/ejercicios?q=${encodeURIComponent(trimmed)}` : '/ejercicios');
    window.dispatchEvent(new CustomEvent('powerred-search', { detail: { query: trimmed } }));
    setMobileSearch(false);
  }

  return (
    <header className={`site-header ${scrolled ? 'is-scrolled' : ''}`}>
      <div className="shell header-inner">
        <a className="brand" href="/" aria-label="Power Red Gym, inicio">
          <PowerRedLogo className="header-logo" />
          <PowerRedWordmark compact />
        </a>
        <nav className="desktop-nav" aria-label="Navegación principal">
          <a className={pathname === '/' ? 'active' : ''} href="/"><Home size={15} /> Inicio</a>
          <a className={pathname.startsWith('/ejercicios') || pathname.startsWith('/ejercicio/') ? 'active' : ''} href="/ejercicios">Ejercicios</a>
        </nav>
        <form className={`global-search ${mobileSearch ? 'mobile-open' : ''}`} onSubmit={submitSearch}>
          <Search size={17} aria-hidden="true" />
          <input aria-label="Buscar ejercicios" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar ejercicio, músculo o equipo" />
          {query && <button type="button" className="search-clear" onClick={() => setQuery('')} aria-label="Limpiar búsqueda"><X size={15} /></button>}
        </form>
        <button className="mobile-search-toggle" aria-label={mobileSearch ? 'Cerrar buscador' : 'Abrir buscador'} onClick={() => setMobileSearch((value) => !value)}>
          {mobileSearch ? <X size={20} /> : <Search size={20} />}
        </button>
      </div>
    </header>
  );
}
