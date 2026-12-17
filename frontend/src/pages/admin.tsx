import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type FormEvent } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import {
  ADMIN_PAGE_SIZE,
  adminApi,
  type AdminStats,
  type AdminUser,
  type InvitedUser,
} from '../api/admin';
import { Alert } from '../components/ui';
import { errorMessage } from '../lib/errors';

const STATS: { key: keyof AdminStats; label: string }[] = [
  { key: 'total', label: 'Usuarios' },
  { key: 'verified', label: 'Verificados' },
  { key: 'active_last_30_days', label: 'Activos (30 días)' },
  { key: 'pending_invitations', label: 'Invitaciones pendientes' },
  { key: 'deactivated', label: 'Desactivados' },
  { key: 'admins', label: 'Admins' },
];

const dateFormat = new Intl.DateTimeFormat('es-ES', { dateStyle: 'short' });
const formatDate = (value: string | null) => (value ? dateFormat.format(new Date(value)) : '—');

export const smallButton =
  'rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-50 disabled:opacity-60';

function useDebounced(value: string, ms = 300) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}

const SECTIONS = {
  users: {
    title: 'Usuarios',
    intro:
      'Gestiona las cuentas. Por protección de datos, desde aquí no se ven los CVs ni las ofertas de nadie.',
  },
  logs: {
    title: 'Logs',
    intro: 'Avisos, errores y acciones de admin de la aplicación, del más reciente al más antiguo.',
  },
};

/** Admin section header; the sidebar chooses which section fills the panel. */
export function AdminLayout() {
  const { pathname } = useLocation();
  const section = SECTIONS[pathname.endsWith('/logs') ? 'logs' : 'users'];
  return (
    <section className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          Administración
        </p>
        <h1 className="text-2xl font-semibold">{section.title}</h1>
        <p className="text-sm text-slate-600">{section.intro}</p>
      </div>
      <Outlet />
    </section>
  );
}

export function AdminUsersPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const query = useDebounced(search.trim());
  const [notice, setNotice] = useState<{ kind: 'success' | 'info'; text: string } | null>(null);

  const stats = useQuery({ queryKey: ['admin', 'stats'], queryFn: adminApi.stats });
  const users = useQuery({
    queryKey: ['admin', 'users', query, page],
    queryFn: () => adminApi.users(query, page),
    placeholderData: keepPreviousData,
  });

  useEffect(() => setPage(1), [query]);

  const refresh = (text: string, kind: 'success' | 'info' = 'success') => {
    setNotice({ kind, text });
    void qc.invalidateQueries({ queryKey: ['admin'] });
  };

  const total = users.data?.total ?? 0;
  const first = total === 0 ? 0 : (page - 1) * ADMIN_PAGE_SIZE + 1;
  const last = Math.min(page * ADMIN_PAGE_SIZE, total);

  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {STATS.map(({ key, label }) => (
          <div key={key} className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
            <dt className="text-xs text-slate-600">{label}</dt>
            <dd className="text-2xl font-semibold">{stats.data ? stats.data[key] : '…'}</dd>
          </div>
        ))}
      </dl>

      <InviteForm
        onInvited={(user) =>
          user.email_sent
            ? refresh(`Invitación enviada a ${user.email}.`)
            : refresh(
                `Se ha creado la cuenta de ${user.email}, pero no se ha podido enviar el email. Prueba más tarde con «Reenviar invitación».`,
                'info',
              )
        }
      />

      {notice && <Alert kind={notice.kind}>{notice.text}</Alert>}

      <div className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="text-lg font-semibold">Usuarios</h2>
          <label className="w-full text-sm sm:w-64">
            <span className="sr-only">Buscar por email</span>
            <input
              type="search"
              placeholder="Buscar por email"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="block w-full rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>
        </div>

        {users.isError && <Alert kind="error">{errorMessage(users.error)}</Alert>}
        {users.isPending && <p className="text-sm text-slate-600">Cargando…</p>}
        {users.data && users.data.items.length === 0 && (
          <p className="text-sm text-slate-600">No hay usuarios que coincidan con la búsqueda.</p>
        )}

        <ul className="divide-y divide-slate-200">
          {users.data?.items.map((user) => (
            <UserRow key={user.id} user={user} onChanged={refresh} />
          ))}
        </ul>

        {total > ADMIN_PAGE_SIZE && (
          <nav
            aria-label="Páginas"
            className="flex items-center justify-between gap-3 pt-2 text-sm"
          >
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
    </div>
  );
}

function InviteForm({ onInvited }: { onInvited: (user: InvitedUser) => void }) {
  const [email, setEmail] = useState('');
  const invite = useMutation({
    mutationFn: () => adminApi.invite(email.trim()),
    onSuccess: (user) => {
      setEmail('');
      onInvited(user);
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    invite.mutate();
  };

  return (
    <form
      onSubmit={submit}
      className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-6"
    >
      <div>
        <h2 className="text-lg font-semibold">Añadir usuario</h2>
        <p className="text-sm text-slate-600">
          Recibirá un email con un enlace, válido 72 horas, para elegir su contraseña. Nunca verás
          su contraseña.
        </p>
      </div>
      {invite.isError && <Alert kind="error">{errorMessage(invite.error)}</Alert>}
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="flex-1 text-sm">
          <span className="sr-only">Email de la persona invitada</span>
          <input
            type="email"
            required
            placeholder="email@ejemplo.com"
            autoComplete="off"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (invite.isError) invite.reset();
            }}
            className="block w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <button
          type="submit"
          disabled={!email.includes('@') || invite.isPending}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:bg-brand-500/60"
        >
          {invite.isPending ? 'Enviando…' : 'Enviar invitación'}
        </button>
      </div>
    </form>
  );
}

export function Badge({
  tone,
  children,
}: {
  tone: 'brand' | 'amber' | 'red' | 'slate';
  children: string;
}) {
  const styles = {
    brand: 'bg-brand-50 text-brand-700',
    amber: 'bg-amber-50 text-amber-800',
    red: 'bg-red-50 text-red-700',
    slate: 'bg-slate-100 text-slate-700',
  }[tone];
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${styles}`}>{children}</span>
  );
}

function UserRow({ user, onChanged }: { user: AdminUser; onChanged: (message: string) => void }) {
  const [confirming, setConfirming] = useState(false);
  const [typed, setTyped] = useState('');
  const isAdmin = user.role === 'admin';

  const action = useMutation({
    mutationFn: async (kind: 'resend' | 'activate' | 'deactivate' | 'delete') => {
      if (kind === 'resend') await adminApi.resendInvitation(user.id);
      else if (kind === 'delete') await adminApi.remove(user.id);
      else await adminApi.setActive(user.id, kind === 'activate');
      return kind;
    },
    onSuccess: (kind) => {
      const messages = {
        resend: `Invitación reenviada a ${user.email}.`,
        activate: `${user.email} puede volver a entrar.`,
        deactivate: `${user.email} ya no puede entrar. Sus datos se conservan.`,
        delete: `Se ha eliminado la cuenta ${user.email} y todos sus datos.`,
      };
      setConfirming(false);
      onChanged(messages[kind]);
    },
  });

  return (
    <li className="space-y-3 py-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="break-all font-medium">{user.email}</span>
            {isAdmin && <Badge tone="brand">Admin</Badge>}
            {!user.is_active && <Badge tone="red">Desactivada</Badge>}
            {user.pending_invitation && <Badge tone="amber">Invitación pendiente</Badge>}
            {!user.is_verified && !user.pending_invitation && (
              <Badge tone="slate">Sin verificar</Badge>
            )}
          </div>
          <p className="text-xs text-slate-600">
            Alta: {formatDate(user.created_at)} · Último acceso: {formatDate(user.last_login_at)} ·
            CVs: {user.cv_count}
          </p>
        </div>
        {isAdmin ? (
          <span className="text-xs text-slate-600">Protegida</span>
        ) : (
          <div className="flex flex-wrap gap-2">
            {user.pending_invitation && (
              <button
                type="button"
                className={smallButton}
                disabled={action.isPending}
                onClick={() => action.mutate('resend')}
              >
                Reenviar invitación
              </button>
            )}
            <button
              type="button"
              className={smallButton}
              disabled={action.isPending}
              onClick={() => action.mutate(user.is_active ? 'deactivate' : 'activate')}
            >
              {user.is_active ? 'Desactivar' : 'Reactivar'}
            </button>
            <button
              type="button"
              className={`${smallButton} text-red-700 hover:bg-red-50`}
              disabled={action.isPending}
              onClick={() => {
                setConfirming(true);
                setTyped('');
              }}
            >
              Eliminar
            </button>
          </div>
        )}
      </div>

      {action.isError && <Alert kind="error">{errorMessage(action.error)}</Alert>}

      {confirming && (
        <div className="space-y-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm">
          <p className="text-red-800">
            Se borrarán la cuenta y todos sus datos (CVs, ofertas y sesiones). No se puede deshacer.
            Si solo quieres bloquear el acceso, usa «Desactivar».
          </p>
          <label className="block">
            <span className="text-red-800">Escribe {user.email} para confirmar</span>
            <input
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              autoComplete="off"
              className="mt-1 block w-full rounded-lg border border-red-200 px-3 py-2"
            />
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={typed.trim().toLowerCase() !== user.email || action.isPending}
              onClick={() => action.mutate('delete')}
              className="rounded-lg bg-[#b91c1c] px-3 py-1.5 font-semibold text-white disabled:opacity-50"
            >
              Eliminar definitivamente
            </button>
            <button type="button" className={smallButton} onClick={() => setConfirming(false)}>
              Cancelar
            </button>
          </div>
        </div>
      )}
    </li>
  );
}
