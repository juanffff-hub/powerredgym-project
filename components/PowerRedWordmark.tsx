import { Dumbbell } from 'lucide-react';

export default function PowerRedWordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className={`wordmark ${compact ? 'wordmark-compact' : ''}`} aria-label="Power Red Gym">
      <span className="wordmark-badge"><Dumbbell aria-hidden="true" /></span>
      <span className="wordmark-copy"><strong>POWER <em>RED</em></strong><small>GYM / TRAIN HARD</small></span>
    </span>
  );
}
