import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { jobApi, type Match, type MatchState, type Point } from '../api/jobs';
import { errorMessage } from '../lib/errors';
import { formatSalary, MATCHES_KEY, scoreBand, shortLocation } from '../lib/matches';
import { Alert } from './ui';

const REMOTE_LABELS: Record<Match['remote'], string | null> = {
  remote: 'Remoto',
  hybrid: 'Híbrido',
  onsite: 'Presencial',
  unknown: null,
};

const secondaryButton =
  'rounded-lg border border-slate-300 px-3 py-1.5 hover:bg-slate-50 disabled:opacity-50';

function Points({ title, points, icon }: { title: string; points: Point[]; icon: string }) {
  if (points.length === 0) return null;
  return (
    <div>
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <ul className="mt-1 space-y-2 text-sm text-slate-700">
        {points.map((p, i) => (
          <li key={i} className="flex gap-2">
            <span aria-hidden>{icon}</span>
            <span>
              {p.text}
              <span className="block text-xs italic text-slate-500">«{p.quote}»</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Description({ id }: { id: string }) {
  const detail = useQuery({ queryKey: ['match', id], queryFn: () => jobApi.match(id) });
  if (detail.isError) return <Alert kind="error">{errorMessage(detail.error)}</Alert>;
  if (!detail.data) return <p className="text-sm text-slate-500">Cargando…</p>;
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label="Descripción de la oferta"
      className="max-h-96 overflow-y-auto whitespace-pre-line break-words rounded-lg bg-slate-50 p-4 text-sm text-slate-700"
    >
      {detail.data.description || 'La fuente no incluye la descripción.'}
    </div>
  );
}

export function MatchCard({ match, cvName }: { match: Match; cvName?: string }) {
  const qc = useQueryClient();
  const [showReasons, setShowReasons] = useState(false);
  const [showDescription, setShowDescription] = useState(false);
  const setState = useMutation({
    mutationFn: (state: MatchState) => jobApi.setState(match.id, state),
    onSuccess: () => qc.invalidateQueries({ queryKey: MATCHES_KEY }),
  });
  const { label, className } = scoreBand(match.score);
  const facts = [
    match.company,
    shortLocation(match.location),
    REMOTE_LABELS[match.remote],
    formatSalary(match),
    match.posted_at && `Publicada el ${new Date(match.posted_at).toLocaleDateString('es-ES')}`,
  ].filter(Boolean);
  const { strengths, gaps, summary, location_compatible: locationOk } = match.explanation;
  const saved = match.state === 'saved';
  const dismissed = match.state === 'dismissed';

  return (
    <li>
      <article
        aria-label={`${match.title}, ${match.company}`}
        className="space-y-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
      >
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 space-y-1">
            <h2 className="break-words font-semibold text-slate-900">{match.title}</h2>
            <p className="text-sm text-slate-600">{facts.join(' · ')}</p>
          </div>
          <div className={`shrink-0 rounded-xl px-3 py-2 text-center ${className}`}>
            <p className="text-xl font-bold leading-none">
              <span>{match.score}</span>
              <span className="text-xs font-normal">/100</span>
            </p>
            <p className="mt-1 text-xs">{label}</p>
          </div>
        </div>

        {match.closed && (
          <p className="text-sm font-semibold text-red-700">Esta oferta ya no está publicada.</p>
        )}
        {!locationOk && (
          <p className="text-sm font-semibold text-amber-800">
            Parece que no admite personas de tu ubicación.
          </p>
        )}
        <p className="text-sm text-slate-700">{summary}</p>

        {showReasons && (
          <div className="grid gap-4 border-t border-slate-100 pt-3 md:grid-cols-2">
            <Points title="Lo que encaja" points={strengths} icon="✅" />
            <Points title="Lo que no aparece en tu CV" points={gaps} icon="⚠️" />
            {cvName && (
              <p className="text-xs text-slate-500 md:col-span-2">
                Comparada con tu CV «{cvName}».
              </p>
            )}
          </div>
        )}
        {showDescription && <Description id={match.id} />}
        {setState.isError && <Alert kind="error">{errorMessage(setState.error)}</Alert>}

        <div className="flex flex-wrap items-center gap-2 text-sm">
          {/* No "nofollow": some sources require a plain link to the original offer. */}
          <a
            href={match.url}
            target="_blank"
            rel="noopener"
            className="rounded-lg bg-brand-600 px-3 py-1.5 font-semibold text-white hover:bg-brand-700"
          >
            Ver oferta original
          </a>
          {strengths.length + gaps.length > 0 && (
            <button
              type="button"
              className={secondaryButton}
              aria-expanded={showReasons}
              onClick={() => setShowReasons(!showReasons)}
            >
              ¿Por qué esta nota?
            </button>
          )}
          <button
            type="button"
            className={secondaryButton}
            aria-expanded={showDescription}
            onClick={() => setShowDescription(!showDescription)}
          >
            Descripción
          </button>
          {!dismissed && (
            <button
              type="button"
              className={secondaryButton}
              disabled={setState.isPending}
              onClick={() => setState.mutate(saved ? 'new' : 'saved')}
            >
              {saved ? 'Quitar de guardadas' : 'Guardar'}
            </button>
          )}
          <button
            type="button"
            className={secondaryButton}
            disabled={setState.isPending}
            onClick={() => setState.mutate(dismissed ? 'new' : 'dismissed')}
          >
            {dismissed ? 'Recuperar' : 'Descartar'}
          </button>
          <a
            href={match.source.homepage}
            target="_blank"
            rel="noopener"
            className="ml-auto text-xs text-slate-500 underline"
          >
            {match.source.attribution}
          </a>
        </div>
      </article>
    </li>
  );
}
