import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ApiError } from '../api/client';
import { cvApi, JOB_SOURCES } from '../api/cvs';
import { jobApi, type MatchFilters, type Run } from '../api/jobs';
import { MatchCard } from '../components/matchCard';
import { Alert, Button } from '../components/ui';
import { errorMessage } from '../lib/errors';
import { isRunActive, MATCHES_KEY, runMessage } from '../lib/matches';
import { CVS_KEY } from './cvs';

const RUN_KEY = ['match-run'] as const;
const POLL_MS = 2000;

const TABS: { state: MatchFilters['state']; label: string; empty: string }[] = [
  {
    state: '',
    label: 'Recomendadas',
    empty: 'Aún no hay ofertas. Pulsa «Buscar ofertas» para encontrar las que encajan con tu CV.',
  },
  { state: 'saved', label: 'Guardadas', empty: 'No has guardado ninguna oferta.' },
  { state: 'dismissed', label: 'Descartadas', empty: 'No has descartado ninguna oferta.' },
];

const NO_FILTERS: Omit<MatchFilters, 'state'> = {
  min_score: '',
  source: '',
  remote: '',
  posted_within_days: '',
};

function RunStatusPanel({ run }: { run: Run }) {
  const { kind, text } = runMessage(run);
  const failedSources = run.failed_sources.map(
    (name) => JOB_SOURCES.find((s) => s.id === name)?.label ?? name,
  );
  return (
    <Alert kind={kind}>
      <p>{text}</p>
      {run.status === 'scoring' && (
        <div
          role="progressbar"
          aria-label="Progreso de la puntuación"
          aria-valuemin={0}
          aria-valuemax={run.total}
          aria-valuenow={run.scored + run.failed}
          className="mt-2 h-2 overflow-hidden rounded-full bg-brand-100"
        >
          <div
            className="h-full bg-brand-600 transition-all"
            style={{ width: `${(100 * (run.scored + run.failed)) / Math.max(run.total, 1)}%` }}
          />
        </div>
      )}
      {failedSources.length > 0 && (
        <p className="mt-1 text-xs">No se ha podido consultar: {failedSources.join(', ')}.</p>
      )}
    </Alert>
  );
}

function ConsentPanel({
  loading,
  onAccept,
  onCancel,
}: {
  loading: boolean;
  onAccept: () => void;
  onCancel: () => void;
}) {
  const [checked, setChecked] = useState(false);
  return (
    <section
      aria-label="Consentimiento"
      className="space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200"
    >
      <h2 className="text-lg font-semibold">Antes de buscar, necesitamos tu permiso</h2>
      <p className="text-sm text-slate-700">Para comparar tu perfil con las ofertas usamos IA:</p>
      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
        <li>
          <strong>Anthropic</strong> recibe tu perfil profesional y tus preferencias, sin nombre,
          email, teléfono ni enlaces.
        </li>
        <li>
          <strong>Voyage AI</strong> recibe solo tus puestos, habilidades y años de experiencia, y
          podría usarlos para entrenar sus modelos.
        </li>
      </ul>
      <label className="flex items-start gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          className="mt-0.5"
          checked={checked}
          onChange={(e) => setChecked(e.target.checked)}
        />
        <span>
          Doy mi consentimiento para este uso de mis datos.{' '}
          <Link className="text-brand-600 underline" to="/privacy" target="_blank">
            Más información
          </Link>
        </span>
      </label>
      <div className="flex gap-3">
        <Button
          className="sm:w-auto"
          loading={loading}
          disabled={!checked || loading}
          onClick={onAccept}
        >
          Aceptar y buscar
        </Button>
        <Button variant="secondary" className="sm:w-auto" onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </section>
  );
}

const FIXES: Record<string, { to: string; label: string }> = {
  no_cv: { to: '/app/cvs', label: 'Ir a Mis CVs' },
  no_roles: { to: '/app/preferences', label: 'Ir a Preferencias' },
};

function StartError({ error }: { error: unknown }) {
  const code = error instanceof ApiError ? error.code : '';
  const fix = FIXES[code];
  return (
    <Alert kind="error">
      {code === 'ai_unavailable'
        ? 'La IA no está disponible ahora mismo. Inténtalo más tarde.'
        : errorMessage(error)}{' '}
      {fix && (
        <Link className="font-semibold underline" to={fix.to}>
          {fix.label}
        </Link>
      )}
    </Alert>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: [value: string, label: string][];
}) {
  return (
    <label className="space-y-1 text-xs font-medium text-slate-600">
      <span className="block">{label}</span>
      <select
        className="block w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-800"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

const hasCode = (error: unknown, code: string) => error instanceof ApiError && error.code === code;

export function JobsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<MatchFilters['state']>('');
  const [filters, setFilters] = useState(NO_FILTERS);

  const run = useQuery({
    queryKey: RUN_KEY,
    queryFn: jobApi.latestRun,
    refetchInterval: (query) => (isRunActive(query.state.data) ? POLL_MS : false),
  });
  const active = isRunActive(run.data);

  const matches = useInfiniteQuery({
    queryKey: [...MATCHES_KEY, { tab, filters }],
    queryFn: ({ pageParam }) => jobApi.matches({ state: tab, ...filters }, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((n, page) => n + page.items.length, 0);
      return last.items.length > 0 && loaded < last.total ? loaded : undefined;
    },
    placeholderData: keepPreviousData,
  });
  const cvs = useQuery({
    queryKey: [...CVS_KEY, { showArchived: false }],
    queryFn: () => cvApi.list(),
  });

  // New scores appear in the list while the search goes on.
  const progress = run.data ? `${run.data.id}:${run.data.status}:${run.data.scored}` : '';
  useEffect(() => {
    if (progress) void qc.invalidateQueries({ queryKey: MATCHES_KEY });
  }, [progress, qc]);

  const start = useMutation({
    mutationFn: (consent: boolean) => jobApi.startRun(consent),
    onSuccess: (data) => {
      qc.setQueryData(RUN_KEY, data);
      void qc.invalidateQueries({ queryKey: RUN_KEY });
    },
    onError: (error) => {
      // Started in another browser tab: show its progress.
      if (hasCode(error, 'run_in_progress')) void qc.invalidateQueries({ queryKey: RUN_KEY });
    },
  });
  const [askConsent, setAskConsent] = useState(false);
  const search = (consent: boolean) =>
    start.mutate(consent, {
      onSuccess: () => setAskConsent(false),
      onError: (error) => setAskConsent(hasCode(error, 'consent_required')),
    });
  const startError = hasCode(start.error, 'consent_required') ? null : start.error;

  const setFilter = (key: keyof typeof NO_FILTERS) => (value: string) =>
    setFilters((current) => ({ ...current, [key]: value }));
  const filtered = Object.values(filters).some(Boolean);
  const items = matches.data?.pages.flatMap((page) => page.items) ?? [];
  const total = matches.data?.pages[0]?.total ?? 0;
  // With a single CV its name adds nothing.
  const cvNames = new Map((cvs.data ?? []).map((cv) => [cv.id, cv.name]));
  const cvName = (id: string | null) => (id && cvNames.size > 1 ? cvNames.get(id) : undefined);
  const firstSearch = active && tab === '' && !filtered;

  return (
    <section className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="max-w-xl">
          <h1 className="text-2xl font-semibold">Ofertas</h1>
          <p className="text-sm text-slate-600">
            Cada búsqueda puntúa hasta 20 ofertas nuevas según tu CV y tus{' '}
            <Link className="text-brand-600 underline" to="/app/preferences">
              preferencias
            </Link>
            . La nota y la explicación las genera una IA y pueden tener errores: revisa siempre la
            oferta original.
          </p>
        </div>
        <Button
          className="sm:w-auto"
          disabled={start.isPending || active}
          aria-busy={start.isPending || active}
          onClick={() => search(false)}
        >
          {active ? 'Buscando…' : 'Buscar ofertas'}
        </Button>
      </div>

      {askConsent && (
        <ConsentPanel
          loading={start.isPending}
          onAccept={() => search(true)}
          onCancel={() => setAskConsent(false)}
        />
      )}
      {startError && <StartError error={startError} />}
      {run.isError && <Alert kind="error">{errorMessage(run.error)}</Alert>}
      {run.data && !startError && !askConsent && <RunStatusPanel run={run.data} />}

      <div className="space-y-4">
        <div className="flex gap-1 border-b border-slate-200" role="group" aria-label="Ver ofertas">
          {TABS.map(({ state, label }) => (
            <button
              key={label}
              type="button"
              aria-pressed={tab === state}
              onClick={() => setTab(state)}
              className={`-mb-px border-b-2 px-3 py-2 text-sm ${
                tab === state
                  ? 'border-brand-600 font-semibold text-brand-700'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <FilterSelect
            label="Nota mínima"
            value={filters.min_score}
            onChange={setFilter('min_score')}
            options={[
              ['', 'Todas'],
              ['40', '40 o más'],
              ['65', '65 o más'],
              ['85', '85 o más'],
            ]}
          />
          <FilterSelect
            label="Modalidad"
            value={filters.remote}
            onChange={setFilter('remote')}
            options={[
              ['', 'Todas'],
              ['remote', 'Remoto'],
              ['hybrid', 'Híbrido'],
              ['onsite', 'Presencial'],
              ['unknown', 'Sin indicar'],
            ]}
          />
          <FilterSelect
            label="Publicada"
            value={filters.posted_within_days}
            onChange={setFilter('posted_within_days')}
            options={[
              ['', 'Cualquier fecha'],
              ['7', 'Última semana'],
              ['30', 'Último mes'],
            ]}
          />
          <FilterSelect
            label="Fuente"
            value={filters.source}
            onChange={setFilter('source')}
            options={[['', 'Todas'], ...JOB_SOURCES.map((s): [string, string] => [s.id, s.label])]}
          />
        </div>
      </div>

      {matches.isPending && <p className="text-slate-500">Cargando…</p>}
      {matches.isError && <Alert kind="error">{errorMessage(matches.error)}</Alert>}
      {matches.data && items.length === 0 && !firstSearch && (
        <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-slate-600">
          {filtered ? (
            <>
              Ninguna oferta cumple estos filtros.{' '}
              <button
                type="button"
                className="text-brand-600 underline"
                onClick={() => setFilters(NO_FILTERS)}
              >
                Quitar filtros
              </button>
            </>
          ) : (
            TABS.find((t) => t.state === tab)?.empty
          )}
        </div>
      )}
      {items.length > 0 && (
        <>
          <p className="text-sm text-slate-600">{total === 1 ? '1 oferta' : `${total} ofertas`}</p>
          <ul className="space-y-3">
            {items.map((match) => (
              <MatchCard key={match.id} match={match} cvName={cvName(match.cv_id)} />
            ))}
          </ul>
        </>
      )}
      {matches.hasNextPage && (
        <Button
          variant="secondary"
          className="sm:w-auto"
          loading={matches.isFetchingNextPage}
          onClick={() => void matches.fetchNextPage()}
        >
          Cargar más
        </Button>
      )}
    </section>
  );
}
