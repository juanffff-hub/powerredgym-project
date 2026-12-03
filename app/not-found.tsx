import Link from 'next/link';

export default function NotFound() {
  return <main className="page-main"><div className="shell empty-state" style={{ marginTop: 90 }}><h2>Movimiento no encontrado</h2><p>Ese ejercicio todavía no está en la guía.</p><Link className="btn btn-primary" href="/ejercicios" style={{ marginTop: 20 }}>Ver ejercicios</Link></div></main>;
}
