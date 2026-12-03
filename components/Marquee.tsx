const words = ['Entrena sin excusas', 'Rompe límites', 'Power Red Gym', 'Fuerza', 'Técnica', 'Disciplina'];

export default function Marquee({ reverse = false }: { reverse?: boolean }) {
  const items = [...words, ...words];
  return (
    <div className={`marquee ${reverse ? 'marquee-reverse' : ''}`} aria-hidden="true">
      <div className="marquee-track">
        {items.map((word, index) => (
          <span key={index} className={index % 2 ? 'marquee-outline' : ''}>{word}<i>✦</i></span>
        ))}
      </div>
    </div>
  );
}
