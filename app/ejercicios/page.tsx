'use client';

import { useEffect, useMemo, useState } from 'react';
import { Search, SlidersHorizontal } from 'lucide-react';
import ExerciseCard from '@/components/ExerciseCard';
import { categorias, ejercicios, equipos, type Categoria, type Equipo } from '@/data/ejercicios';

export default function ExercisesPage() {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<Categoria | 'Todas'>('Todas');
  const [equipment, setEquipment] = useState<Equipo | 'Todos'>('Todos');

  useEffect(() => {
    function readUrlFilters() {
      const params = new URLSearchParams(window.location.search);
      setQuery(params.get('q') ?? '');
      setCategory((params.get('categoria') as Categoria) || 'Todas');
    }
    function readGlobalSearch(event: Event) {
      const detail = (event as CustomEvent<{ query?: string }>).detail;
      setQuery(detail?.query ?? '');
      setCategory('Todas');
      setEquipment('Todos');
    }
    readUrlFilters();
    window.addEventListener('powerred-search', readGlobalSearch);
    return () => window.removeEventListener('powerred-search', readGlobalSearch);
  }, []);

  const filtered = useMemo(() => {
    const normalized = query.toLocaleLowerCase('es');
    return ejercicios.filter((item) => {
      const searchable = `${item.nombre} ${item.categoria} ${item.equipo} ${item.descripcion}`.toLocaleLowerCase('es');
      return (category === 'Todas' || item.categoria === category) && (equipment === 'Todos' || item.equipo === equipment) && searchable.includes(normalized);
    });
  }, [category, equipment, query]);

  return (
    <main className="page-main">
      <section className="listing-head"><div className="shell"><span className="eyebrow">Biblioteca de movimiento</span><h1>Todos los ejercicios</h1><p>Consulta la técnica, revisa el equipo y encuentra una alternativa si la estación está ocupada.</p></div></section>
      <section className="shell">
        <div className="filter-panel">
          <div className="local-filter"><Search size={16} /><input aria-label="Filtrar ejercicios" placeholder="Filtrar en esta lista" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
          <span className="filter-label"><SlidersHorizontal size={14} style={{ verticalAlign: 'middle' }} /> Músculo</span>
          <button className={`filter-chip ${category === 'Todas' ? 'active' : ''}`} onClick={() => setCategory('Todas')}>Todos</button>
          {categorias.map((item) => <button key={item} className={`filter-chip ${category === item ? 'active' : ''}`} onClick={() => setCategory(item)}>{item}</button>)}
        </div>
        <div className="filter-panel" style={{ paddingTop: 0 }}>
          <span className="filter-label">Equipo</span>
          <button className={`filter-chip ${equipment === 'Todos' ? 'active' : ''}`} onClick={() => setEquipment('Todos')}>Todos</button>
          {equipos.map((item) => <button key={item} className={`filter-chip ${equipment === item ? 'active' : ''}`} onClick={() => setEquipment(item)}>{item}</button>)}
        </div>
        <p style={{ color: '#777', fontSize: 12, margin: '4px 0 0' }}>{filtered.length} {filtered.length === 1 ? 'ejercicio encontrado' : 'ejercicios encontrados'}</p>
        <div className="listing-grid">
          {filtered.length > 0 ? filtered.map((ejercicio) => <ExerciseCard key={ejercicio.slug} ejercicio={ejercicio} />) : <div className="empty-state"><h2>No encontramos ese movimiento</h2><p>Prueba con otro nombre, músculo o equipo.</p></div>}
        </div>
      </section>
    </main>
  );
}
