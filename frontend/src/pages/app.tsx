import { useEffect, useState, type ReactNode } from 'react';
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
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
  { to: '/app/preferences', label: 'Preferencias' },
  { to: '/app/jobs', label: 'Ofertas' },
  { to: '/app/cvs', label: 'Mis CVs' },
  { to: '/app/applications', label: 'Candidaturas', soon: 'Sprint 4' },
  { to: '/app/alerts', label: 'Alertas', soon: 'Sprint 5' },
  { to: '/app/stats', label: 'Estadísticas', soon: 'Sprint 5' },
];

const ADMIN_NAV: NavItem[] = [
  { to: '/app/admin/users', label: 'Usuarios' },
  { to: '/app/admin/logs', label: 'Logs' },
];

const navClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center justify-between whitespace-nowrap rounded-lg px-3 py-2 text-sm ${
    isActive ? 'bg-brand-50 font-semibold text-brand-700' : 'text-slate-700 hover:bg-slate-100'
  }`;

const adminChildClass = ({ isActive }: { isActive: boolean }) =>
  `block whitespace-nowrap rounded-lg px-3 py-1.5 text-sm ${
    isActive
      ? 'bg-white font-semibold text-brand-700 shadow-sm ring-1 ring-slate-200'
      : 'text-slate-700 hover:bg-white/60'
  }`;

/**
 * «Administración» sits in its own slate block so admins can tell it apart. Choosing it opens the
 * first section and takes the selection, like any other item; inside it, the button folds the list.
 */
function AdminNavGroup() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const inside = pathname.startsWith('/app/admin');
  const [open, setOpen] = useState(inside);
  useEffect(() => {
    if (inside) setOpen(true);
  }, [inside]);

  const choose = () => {
    if (inside) {
      setOpen((o) => !o);
    } else {
      setOpen(true);
      navigate('/app/admin');
    }
  };

  return (
    <div className="flex gap-1 rounded-xl bg-slate-100 p-1 ring-1 ring-slate-200 md:mt-3 md:flex-col">
      <button
        type="button"
        aria-expanded={open}
        aria-controls="admin-nav"
        aria-current={inside ? 'page' : undefined}
        onClick={choose}
        className={`flex items-center justify-between gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-left text-sm ${
          inside
            ? 'bg-brand-50 font-semibold text-brand-700'
            : 'font-medium text-slate-700 hover:bg-slate-200'
        }`}
      >
        <span className="flex items-center gap-2">
          <svg aria-hidden="true" viewBox="0 0 20 20" className="h-4 w-4 shrink-0">
            <path
              d="M10 2l6 2.5v4.5c0 4-2.6 7.2-6 8.5-3.4-1.3-6-4.5-6-8.5V4.5L10 2z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
            />
          </svg>
          Administración
        </span>
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          className={`h-4 w-4 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`}
        >
          <path d="M5 7l5 6 5-6" fill="none" stroke="currentColor" strokeWidth="2" />
        </svg>
      </button>
      {open && (
        <div id="admin-nav" className="flex gap-1 md:flex-col md:pl-6">
          {ADMIN_NAV.map((item) => (
            <NavLink key={item.to} to={item.to} className={adminChildClass}>
              {item.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  );
}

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
            OneJobHub
          </Link>
        </div>
        <nav aria-label="Principal" className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={navClass}>
              {item.label}
              {item.soon && <span className="ml-2 text-[10px] text-slate-500">{item.soon}</span>}
            </NavLink>
          ))}
          {user?.role === 'admin' && <AdminNavGroup />}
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

interface Step {
  title: string;
  text: string;
  link?: { to: string; label: string };
  soon?: boolean;
}

/** The real order of a job search in OneJobHub, explained in plain words. */
const STEPS: Step[] = [
  {
    title: 'Sube tu CV',
    text: 'Es lo primero. Sube tu CV o el PDF de tu perfil de LinkedIn y la IA lo convertirá en un perfil que puedes revisar y corregir. Con él sabremos qué ofertas encajan contigo.',
    link: { to: '/app/cvs', label: 'Ir a Mis CVs' },
  },
  {
    title: 'Cuéntanos qué buscas',
    text: 'Indica el puesto, la ubicación y la modalidad que prefieres. Si no pones ningún puesto, intentaremos deducirlo de tu CV.',
    link: { to: '/app/preferences', label: 'Ir a Preferencias' },
  },
  {
    title: 'Descubre tus ofertas',
    text: 'Buscamos en varias fuentes de empleo y puntuamos cada oferta de 0 a 100 según tu CV, explicándote por qué encaja. Guarda las que te interesen y descarta el resto.',
    link: { to: '/app/jobs', label: 'Ir a Ofertas' },
  },
  {
    title: 'Prepara tu candidatura',
    text: 'Elige qué versión de tu CV quieres usar. La IA te sugerirá cómo adaptarla a la oferta y te preparará la carta de presentación.',
    soon: true,
  },
  {
    title: 'Envíala en la web de la oferta',
    text: 'Te llevamos a la oferta original y la envías tú. OneJobHub nunca envía nada en tu nombre.',
    soon: true,
  },
  {
    title: 'Sigue tus candidaturas',
    text: 'Apunta en qué punto está cada una (enviada, entrevista, oferta recibida…) y añade tus notas, todo en un mismo sitio.',
    soon: true,
  },
];

export function DashboardPage() {
  const { data: user } = useCurrentUser();
  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Hola, {user?.email}</h1>
        <p className="mt-1 text-slate-600">
          OneJobHub reúne tu búsqueda de empleo en un solo lugar: tus CVs, las ofertas que encajan
          contigo y tus candidaturas. Así funciona, paso a paso:
        </p>
      </div>
      <ol className="space-y-3">
        {STEPS.map((step, index) => (
          <li
            key={step.title}
            className="flex gap-4 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5"
          >
            <span
              aria-hidden="true"
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${
                step.soon ? 'bg-slate-100 text-slate-600' : 'bg-brand-600 text-white'
              }`}
            >
              {index + 1}
            </span>
            <div className="min-w-0 space-y-1">
              <h2 className="flex flex-wrap items-center gap-2 font-semibold">
                <span className="sr-only">Paso {index + 1}: </span>
                {step.title}
                {step.soon && (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                    Próximamente
                  </span>
                )}
              </h2>
              <p className="text-sm text-slate-700">{step.text}</p>
              {step.link && (
                <Link
                  to={step.link.to}
                  className="inline-block pt-1 text-sm font-medium text-brand-600 underline"
                >
                  {step.link.label}
                </Link>
              )}
            </div>
          </li>
        ))}
      </ol>
      <p className="rounded-2xl bg-brand-50 p-4 text-sm text-brand-700">
        <strong>Muy pronto:</strong> alertas diarias por email con las ofertas nuevas que encajen
        contigo, para que no tengas que buscar cada día.
      </p>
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
