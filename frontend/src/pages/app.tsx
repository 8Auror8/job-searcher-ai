import type { ReactNode } from 'react';
import { Link, Navigate, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useCurrentUser, useLogout } from '../auth/hooks';
import { ThemeToggle } from '../components/themeToggle';

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  soon?: string;
}

const NAV: NavItem[] = [
  { to: '/app', label: 'Inicio', end: true },
  { to: '/app/jobs', label: 'Ofertas' },
  { to: '/app/cvs', label: 'Mis CVs' },
  { to: '/app/preferences', label: 'Preferencias' },
  { to: '/app/applications', label: 'Candidaturas', soon: 'Sprint 4' },
  { to: '/app/alerts', label: 'Alertas', soon: 'Sprint 5' },
  { to: '/app/stats', label: 'Estadísticas', soon: 'Sprint 5' },
];

const ADMIN_NAV: NavItem = { to: '/app/admin', label: 'Administración' };

/** Hides admin screens from other users. The API enforces the real check (ADR-0007). */
export function RequireAdmin({ children }: { children: ReactNode }) {
  const { data: user } = useCurrentUser();
  if (user?.role !== 'admin') return <Navigate to="/app" replace />;
  return <>{children}</>;
}

export function AppLayout() {
  const { data: user } = useCurrentUser();
  const logout = useLogout();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-slate-200 bg-white md:w-60 md:border-b-0 md:border-r">
        <div className="flex items-center justify-between p-4 md:block">
          <Link to="/app" className="text-lg font-bold text-brand-700">
            JobPilot AI
          </Link>
        </div>
        <nav aria-label="Principal" className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col">
          {[...NAV, ...(user?.role === 'admin' ? [ADMIN_NAV] : [])].map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex items-center justify-between whitespace-nowrap rounded-lg px-3 py-2 text-sm ${
                  isActive
                    ? 'bg-brand-50 font-semibold text-brand-700'
                    : 'text-slate-700 hover:bg-slate-100'
                }`
              }
            >
              {item.label}
              {item.soon && <span className="ml-2 text-[10px] text-slate-500">{item.soon}</span>}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-end gap-3 border-b border-slate-200 bg-white px-4 py-3 md:px-6 text-sm">
          <span className="min-w-0 truncate text-slate-600">{user?.email}</span>
          <ThemeToggle className="shrink-0" />
          <button
            type="button"
            className="shrink-0 rounded-lg border border-slate-300 px-3 py-1.5 hover:bg-slate-50"
            onClick={() => logout.mutate(undefined, { onSettled: () => navigate('/login') })}
          >
            Cerrar sesión
          </button>
        </header>
        <main className="mx-auto w-full max-w-4xl p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function DashboardPage() {
  const { data: user } = useCurrentUser();
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold">Hola, {user?.email}</h1>
      <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="font-semibold">Primeros pasos</h2>
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm text-slate-700">
          <li>
            <Link className="text-brand-600 underline" to="/app/cvs">
              Sube tu CV o el PDF de tu perfil de LinkedIn
            </Link>
            .
          </li>
          <li>
            <Link className="text-brand-600 underline" to="/app/preferences">
              Indica qué tipo de puesto buscas
            </Link>
            .
          </li>
          <li>
            <Link className="text-brand-600 underline" to="/app/jobs">
              Revisa las ofertas que mejor encajan contigo
            </Link>
            .
          </li>
          <li>Prepara tu candidatura con IA y envíala en la web de la oferta.</li>
        </ol>
      </div>
    </section>
  );
}

export function ComingSoonPage({ title }: { title: string }) {
  return (
    <section className="space-y-2">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-slate-600">Esta sección estará disponible en próximos sprints.</p>
    </section>
  );
}
