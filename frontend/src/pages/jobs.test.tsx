import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { App } from '../App';
import type { Match, Run } from '../api/jobs';
import { formatSalary, shortLocation } from '../lib/matches';
import { apiError, fakeUser, mockApi, renderWithProviders } from '../test/utils';

const match: Match = {
  id: 'm-1',
  score: 82,
  state: 'new',
  explanation: {
    summary: 'Cubres casi todo lo que piden.',
    strengths: [{ text: 'Tienes experiencia con Python.', quote: 'APIs con Python' }],
    gaps: [{ text: 'Kubernetes no aparece en tu CV.', quote: 'Kubernetes required' }],
    location_compatible: true,
  },
  cv_id: 'cv-1',
  scored_at: '2026-12-16T10:00:00Z',
  title: 'Python Developer',
  company: 'Empresa Ficticia',
  location: 'Madrid',
  remote: 'hybrid',
  url: 'https://example.com/jobs/1',
  employment_type: null,
  salary_min: 35000,
  salary_max: 45000,
  salary_currency: 'EUR',
  salary_period: 'year',
  posted_at: '2026-12-10T10:00:00Z',
  closed: false,
  source: {
    name: 'jobicy',
    label: 'Jobicy',
    homepage: 'https://jobicy.com',
    attribution: 'Oferta de Jobicy',
  },
};

const run: Run = {
  id: 'r-1',
  status: 'done',
  total: 1,
  scored: 1,
  failed: 0,
  failed_sources: [],
  error: null,
  created_at: '2026-12-16T10:00:00Z',
  finished_at: '2026-12-16T10:01:00Z',
};

interface Backend {
  items: Match[];
  latest: Run | null;
  /** Answers POST /runs. */
  start: (consent: boolean) => { status: number; body?: unknown };
  urls: string[];
}

/** A tiny fake API that keeps the state of each offer, like the real one. */
function fakeBackend(initial: Partial<Backend> = {}): Backend {
  const backend: Backend = {
    items: [match],
    latest: null,
    start: () => ({ status: 202, body: run }),
    urls: [],
    ...initial,
  };
  mockApi((url, init) => {
    backend.urls.push(url);
    if (url === '/api/users/me') return { status: 200, body: fakeUser };
    if (url.startsWith('/api/cvs')) return { status: 200, body: [] };
    if (url === '/api/jobs/runs/latest') return { status: 200, body: backend.latest };
    if (url === '/api/jobs/runs') {
      return backend.start((JSON.parse(String(init.body)) as { consent: boolean }).consent);
    }
    if (url.startsWith('/api/jobs/matches?')) {
      const params = new URL(url, 'http://x').searchParams;
      const state = params.get('state');
      const found = backend.items.filter((m) =>
        state ? m.state === state : m.state !== 'dismissed',
      );
      const offset = Number(params.get('offset'));
      return {
        status: 200,
        body: { items: found.slice(offset, offset + 20), total: found.length },
      };
    }
    const id = url.split('/').pop();
    if (init.method === 'PATCH') {
      const patch = JSON.parse(String(init.body)) as Pick<Match, 'state'>;
      backend.items = backend.items.map((m) => (m.id === id ? { ...m, ...patch } : m));
      return { status: 200, body: backend.items.find((m) => m.id === id) };
    }
    return { status: 200, body: { ...match, description: 'Texto completo', tags: [] } };
  });
  return backend;
}

const openPage = () => renderWithProviders(<App />, { route: '/app/jobs' });
const card = () => screen.findByRole('article', { name: /Python Developer/ });

describe('Jobs page', () => {
  it('shows the score, the reasons, the attribution and the original link', async () => {
    fakeBackend();
    openPage();
    const offer = within(await card());
    expect(offer.getByText('82')).toBeVisible();
    expect(offer.getByText('Encaje alto')).toBeVisible();
    expect(
      offer.getByText(/Empresa Ficticia · Madrid · Híbrido · 35\.000 – 45\.000 EUR al año/),
    ).toBeVisible();
    expect(offer.getByRole('link', { name: 'Ver oferta original' })).toHaveAttribute(
      'href',
      match.url,
    );
    expect(offer.getByRole('link', { name: 'Oferta de Jobicy' })).toHaveAttribute(
      'href',
      'https://jobicy.com',
    );

    expect(offer.queryByText(/Kubernetes no aparece/)).not.toBeInTheDocument();
    await userEvent.click(offer.getByRole('button', { name: '¿Por qué esta nota?' }));
    expect(offer.getByText(/Kubernetes no aparece/)).toBeVisible();
    expect(offer.getByText('«Kubernetes required»')).toBeVisible();

    await userEvent.click(offer.getByRole('button', { name: 'Descripción' }));
    expect(await offer.findByText('Texto completo')).toBeVisible();
  });

  it('asks for consent before the first search and follows its progress', async () => {
    const consents: boolean[] = [];
    const backend = fakeBackend({ items: [] });
    backend.start = (consent) => {
      consents.push(consent);
      if (!consent) return apiError('consent_required', 400);
      backend.latest = { ...run, status: 'scoring', total: 20, scored: 5 };
      return { status: 202, body: { ...run, status: 'searching', total: 0, scored: 0 } };
    };
    openPage();
    expect(await screen.findByText(/Aún no hay ofertas/)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Buscar ofertas' }));

    const accept = await screen.findByRole('button', { name: 'Aceptar y buscar' });
    expect(accept).toBeDisabled();
    expect(screen.getByText(/sin enviar tus datos a nadie/)).toBeVisible();
    expect(screen.queryByText(/Voyage/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('checkbox', { name: /Doy mi consentimiento/ }));
    await userEvent.click(accept);

    expect(await screen.findByText('Puntuando ofertas con IA: 5 de 20')).toBeVisible();
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '5');
    expect(screen.getByRole('button', { name: 'Buscando…' })).toBeDisabled();
    expect(consents).toEqual([false, true]);

    backend.latest = run;
    backend.items = [match];
    expect(await screen.findByText(/1 oferta puntuada/, {}, { timeout: 4000 })).toBeVisible();
    expect(await card()).toBeVisible();
  });

  it('saves, dismisses and recovers offers', async () => {
    const backend = fakeBackend();
    openPage();
    await userEvent.click(within(await card()).getByRole('button', { name: 'Guardar' }));
    expect(await screen.findByRole('button', { name: 'Quitar de guardadas' })).toBeVisible();

    await userEvent.click(screen.getByRole('button', { name: 'Descartar' }));
    await waitFor(() => expect(screen.queryByRole('article')).not.toBeInTheDocument());
    await userEvent.click(screen.getByRole('button', { name: 'Descartadas' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Recuperar' }));
    expect(await screen.findByText('No has descartado ninguna oferta.')).toBeVisible();
    expect(backend.items[0]?.state).toBe('new');
  });

  it('sends the filters and can clear them', async () => {
    const backend = fakeBackend({ items: [] });
    openPage();
    await userEvent.selectOptions(await screen.findByLabelText('Nota mínima'), '65');
    await userEvent.selectOptions(screen.getByLabelText('Modalidad'), 'remote');
    await userEvent.click(await screen.findByRole('button', { name: 'Quitar filtros' }));
    expect(screen.getByLabelText('Nota mínima')).toHaveValue('');
    expect(backend.urls).toContain(
      '/api/jobs/matches?limit=20&offset=0&min_score=65&remote=remote',
    );
  });

  it('loads more offers', async () => {
    fakeBackend({ items: Array.from({ length: 21 }, (_, i) => ({ ...match, id: `m-${i}` })) });
    openPage();
    expect(await screen.findAllByRole('article')).toHaveLength(20);
    await userEvent.click(screen.getByRole('button', { name: 'Cargar más' }));
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(21));
    expect(screen.queryByRole('button', { name: 'Cargar más' })).not.toBeInTheDocument();
  });

  it.each([
    ['no_cv', 'Ir a Mis CVs', '/app/cvs'],
    ['no_roles', 'Ir a Preferencias', '/app/preferences'],
  ])('explains how to solve %s', async (code, name, href) => {
    fakeBackend({ items: [], start: () => apiError(code, 409) });
    openPage();
    await userEvent.click(await screen.findByRole('button', { name: 'Buscar ofertas' }));
    expect(await screen.findByRole('link', { name })).toHaveAttribute('href', href);
  });

  it('reports failed runs, failed sources and unsuitable offers', async () => {
    const explanation = { ...match.explanation, location_compatible: false };
    fakeBackend({
      items: [{ ...match, closed: true, explanation }],
      latest: { ...run, status: 'failed', error: 'ai_unavailable', failed_sources: ['lever'] },
    });
    openPage();
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('La IA no está disponible ahora mismo.');
    expect(alert).toHaveTextContent('No se ha podido consultar: Lever (empresas).');
    expect(await screen.findByText('Esta oferta ya no está publicada.')).toBeVisible();
    expect(screen.getByText('Parece que no admite personas de tu ubicación.')).toBeVisible();
  });

  it('shortens long lists of countries', () => {
    expect(shortLocation('Madrid, Spain')).toBe('Madrid, Spain');
    expect(shortLocation('Austria, Belgium, France, Germany, Italy, Spain')).toBe('Varios países');
  });

  it('formats salaries', () => {
    const salary = (min: number | null, max: number | null) =>
      formatSalary({ ...match, salary_min: min, salary_max: max });
    expect(salary(null, null)).toBeNull();
    expect(salary(30000, null)).toBe('Desde 30.000 EUR al año');
    expect(salary(null, 50000)).toBe('Hasta 50.000 EUR al año');
    expect(salary(40000, 40000)).toBe('40.000 EUR al año');
  });
});
