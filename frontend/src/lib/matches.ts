import type { Match, Run } from '../api/jobs';

export const MATCHES_KEY = ['matches'] as const;

/** Same bands as the scoring prompt (backend/app/prompts/job_match_v2.md). */
export function scoreBand(score: number): { label: string; className: string } {
  if (score >= 85) return { label: 'Encaje muy alto', className: 'bg-green-100 text-green-800' };
  if (score >= 65) return { label: 'Encaje alto', className: 'bg-green-50 text-green-700' };
  if (score >= 40) return { label: 'Encaje medio', className: 'bg-amber-50 text-amber-800' };
  return { label: 'Encaje bajo', className: 'bg-slate-100 text-slate-700' };
}

const PERIODS: Record<string, string> = {
  year: 'al año',
  month: 'al mes',
  week: 'a la semana',
  day: 'al día',
  hour: 'por hora',
};

export function formatSalary(match: Match): string | null {
  const amount = (n: number) => n.toLocaleString('es-ES', { maximumFractionDigits: 0 });
  const { salary_min: min, salary_max: max } = match;
  let text: string;
  if (min && max) text = min === max ? amount(max) : `${amount(min)} – ${amount(max)}`;
  else if (max) text = `Hasta ${amount(max)}`;
  else if (min) text = `Desde ${amount(min)}`;
  else return null;
  const period = match.salary_period ? PERIODS[match.salary_period] : undefined;
  return [text, match.salary_currency, period].filter(Boolean).join(' ');
}

/** Some sources list dozens of countries. Every stored offer is open to Spain. */
export function shortLocation(location: string): string {
  return location.split(',').length > 5 ? 'Varios países' : location;
}

export const isRunActive = (run: Run | null | undefined): boolean =>
  run?.status === 'searching' || run?.status === 'ranking' || run?.status === 'scoring';

const FAILURES: Record<string, string> = {
  ai_unavailable: 'La IA no está disponible ahora mismo.',
  interrupted: 'La búsqueda se interrumpió.',
};

export function runMessage(run: Run): { kind: 'success' | 'info' | 'error'; text: string } {
  switch (run.status) {
    case 'searching':
      return { kind: 'info', text: 'Buscando ofertas en las fuentes…' };
    case 'ranking':
      return { kind: 'info', text: 'Eligiendo las ofertas más parecidas a tu perfil…' };
    case 'scoring':
      return {
        kind: 'info',
        text: `Puntuando ofertas con IA: ${run.scored + run.failed} de ${run.total}`,
      };
    case 'failed': {
      const reason = FAILURES[run.error ?? ''] ?? 'La búsqueda ha fallado.';
      const kept = run.scored > 0 ? ' Las ofertas ya puntuadas se han guardado.' : '';
      return { kind: 'error', text: `${reason}${kept} Inténtalo de nuevo más tarde.` };
    }
    case 'done': {
      if (run.total === 0)
        return {
          kind: 'success',
          text: 'Búsqueda terminada: no hay ofertas nuevas que puntuar con tus preferencias.',
        };
      const scored = run.scored === 1 ? '1 oferta puntuada' : `${run.scored} ofertas puntuadas`;
      const failed = run.failed > 0 ? ` (${run.failed} sin puntuar por un fallo)` : '';
      return { kind: 'success', text: `Última búsqueda: ${scored}${failed}.` };
    }
  }
}
