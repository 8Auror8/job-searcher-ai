import { Link } from 'react-router-dom';
import { ThemeToggle } from '../components/themeToggle';

export function LandingPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center gap-8 px-6 py-16">
      <ThemeToggle className="fixed right-4 top-4" />
      <p className="text-sm font-semibold uppercase tracking-wide text-brand-600">
        OneJobHub · Tu búsqueda de empleo en un solo lugar
      </p>
      <h1 className="text-4xl font-bold leading-tight sm:text-5xl">
        Tus CVs, tus ofertas y tus candidaturas, en un solo lugar.
      </h1>
      <p className="max-w-2xl text-lg text-slate-600">
        Sube tu CV y la IA busca ofertas en varias fuentes, puntúa cada una según tu perfil, te
        explica por qué encaja y te prepara la candidatura. Sin saltar de web en web. Tú decides y
        la envías.
      </p>
      <div className="flex flex-wrap gap-3">
        <Link
          to="/register"
          className="rounded-lg bg-brand-600 px-5 py-3 font-semibold text-white hover:bg-brand-700"
        >
          Crear cuenta gratis
        </Link>
        <Link
          to="/login"
          className="rounded-lg border border-slate-300 bg-white px-5 py-3 font-semibold hover:bg-slate-50"
        >
          Iniciar sesión
        </Link>
      </div>
    </main>
  );
}

export function PrivacyPage() {
  return (
    <main className="mx-auto max-w-3xl space-y-4 px-6 py-12">
      <h1 className="text-3xl font-bold">Política de privacidad</h1>
      <p className="text-slate-700">
        Borrador. La política completa se publicará en el Sprint 6 (ver <code>docs/legal.md</code>).
        Resumen: solo tratamos tu CV con tu consentimiento para buscar ofertas y preparar
        candidaturas, nunca enviamos candidaturas en tu nombre y puedes exportar o borrar tus datos
        cuando quieras.
      </p>
      <Link className="text-brand-600 underline" to="/">
        Volver
      </Link>
    </main>
  );
}

export function NotFoundPage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4">
      <h1 className="text-2xl font-semibold">Página no encontrada</h1>
      <Link className="text-brand-600 underline" to="/">
        Ir al inicio
      </Link>
    </main>
  );
}
