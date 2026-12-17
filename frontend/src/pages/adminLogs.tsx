import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { adminApi, LOGS_PAGE_SIZE, type LogEvent, type LogLevel } from '../api/admin';
import { Alert } from '../components/ui';
import { errorMessage } from '../lib/errors';
import { Badge, smallButton } from './admin';

const FILTERS: { value: LogLevel | ''; label: string }[] = [
  { value: '', label: 'Todos' },
  { value: 'error', label: 'Errores' },
  { value: 'warning', label: 'Avisos' },
  { value: 'info', label: 'Acciones de admin' },
];

const LEVELS: Record<LogLevel, { label: string; tone: 'red' | 'amber' | 'brand' }> = {
  error: { label: 'Error', tone: 'red' },
  warning: { label: 'Aviso', tone: 'amber' },
  info: { label: 'Info', tone: 'brand' },
};

/** Plain-language names for the events the API records. Unknown ones show their code. */
const EVENTS: Record<string, string> = {
  email_send_failed: 'No se pudo enviar un email',
  admin_action: 'Acción de administración',
  unhandled_error: 'Error inesperado del servidor',
  ai_call_failed: 'Falló una llamada a la IA',
  ai_rate_limited: 'La IA ha alcanzado su límite de uso',
  ai_bad_output: 'La IA devolvió una respuesta no válida',
  ai_bad_stop: 'La IA no terminó su respuesta',
  match_run_failed: 'Falló una búsqueda de ofertas',
  embeddings_unavailable: 'Búsqueda semántica no disponible',
  embeddings_incomplete: 'Búsqueda semántica incompleta',
  job_items_skipped: 'Se descartaron ofertas de una fuente',
  refresh_token_reuse: 'Posible robo de sesión: se cerraron las sesiones',
};

const ACTIONS: Record<string, string> = {
  invite: 'Invitación',
  reinvite: 'Reenvío de invitación',
  activate: 'Reactivación',
  deactivate: 'Desactivación',
  delete: 'Eliminación de cuenta',
};

const timeFormat = new Intl.DateTimeFormat('es-ES', { dateStyle: 'short', timeStyle: 'medium' });

function title(item: LogEvent): string {
  const base = EVENTS[item.event] ?? item.event;
  const action = item.event === 'admin_action' ? ACTIONS[String(item.details.action)] : undefined;
  return action ? `${base}: ${action}` : base;
}

export function AdminLogsPage() {
  const [level, setLevel] = useState<LogLevel | ''>('');
  const [page, setPage] = useState(1);
  const logs = useQuery({
    queryKey: ['admin', 'logs', level, page],
    queryFn: () => adminApi.logs(level, page),
    placeholderData: keepPreviousData,
  });

  const total = logs.data?.total ?? 0;
  const first = total === 0 ? 0 : (page - 1) * LOGS_PAGE_SIZE + 1;
  const last = Math.min(page * LOGS_PAGE_SIZE, total);

  return (
    <div className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Filtrar por tipo" className="flex flex-wrap gap-2">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              aria-pressed={level === f.value}
              className={`${smallButton} ${level === f.value ? 'border-brand-600 font-semibold text-brand-600' : ''}`}
              onClick={() => {
                setLevel(f.value);
                setPage(1);
              }}
            >
              {f.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          className={smallButton}
          disabled={logs.isFetching}
          onClick={() => void logs.refetch()}
        >
          {logs.isFetching ? 'Actualizando…' : 'Actualizar'}
        </button>
      </div>

      <p className="text-xs text-slate-600">
        Se guardan los avisos, los errores y las acciones de admin durante{' '}
        {logs.data?.retention_days ?? 30} días. Nunca se guardan emails, contraseñas ni el contenido
        de CVs u ofertas.
      </p>

      {logs.isError && <Alert kind="error">{errorMessage(logs.error)}</Alert>}
      {logs.data && logs.data.items.length === 0 && (
        <p className="py-6 text-center text-sm text-slate-600">
          No hay registros de este tipo. Todo en orden.
        </p>
      )}

      <ul className="divide-y divide-slate-200">
        {logs.data?.items.map((item) => (
          <li key={item.id} className="space-y-1 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={LEVELS[item.level]?.tone ?? 'slate'}>
                {LEVELS[item.level]?.label ?? item.level}
              </Badge>
              <span className="font-medium">{title(item)}</span>
              <time className="ml-auto text-xs text-slate-600" dateTime={item.created_at}>
                {timeFormat.format(new Date(item.created_at))}
              </time>
            </div>
            <dl className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs text-slate-600">
              <dt className="sr-only">Código</dt>
              <dd>{item.event}</dd>
              {Object.entries(item.details).map(([key, value]) => (
                <div key={key} className="flex gap-1">
                  <dt>{key}:</dt>
                  <dd className="break-all">{String(value)}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>

      {total > LOGS_PAGE_SIZE && (
        <nav aria-label="Páginas" className="flex items-center justify-between pt-2 text-sm">
          <span className="text-slate-600">
            {first}–{last} de {total}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              className={smallButton}
              disabled={page === 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Anterior
            </button>
            <button
              type="button"
              className={smallButton}
              disabled={last >= total}
              onClick={() => setPage((p) => p + 1)}
            >
              Siguiente
            </button>
          </div>
        </nav>
      )}
    </div>
  );
}
