import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from '../App';
import { apiError, fakeUser, mockApi, renderWithProviders } from '../test/utils';

function signedInAs(user: Omit<typeof fakeUser, 'role'> & { role: 'user' | 'admin' }) {
  mockApi((url) =>
    url === '/api/users/me' ? { status: 200, body: user } : apiError('not_found', 404),
  );
}

describe('home and menu', () => {
  it('explains the job search step by step, starting with the CV', async () => {
    signedInAs(fakeUser);
    renderWithProviders(<App />, { route: '/app' });
    await screen.findByRole('heading', { name: /Hola/ });

    const steps = within(screen.getByRole('list')).getAllByRole('heading');
    expect(steps.map((s) => s.textContent?.replace(/^Paso \d+: /, ''))).toEqual([
      'Sube tu CV',
      'Cuéntanos qué buscas',
      'Descubre tus ofertas',
      'Prepara tu candidaturaPróximamente',
      'Envíala en la web de la ofertaPróximamente',
      'Sigue tus candidaturasPróximamente',
    ]);
    expect(screen.getByRole('link', { name: 'Ir a Mis CVs' })).toHaveAttribute('href', '/app/cvs');
  });

  it('lists the sections in the agreed order, with admin only for admins', async () => {
    signedInAs(fakeUser);
    const { unmount } = renderWithProviders(<App />, { route: '/app' });
    const nav = await screen.findByRole('navigation', { name: 'Principal' });
    const labels = within(nav)
      .getAllByRole('link')
      .map((l) => l.textContent?.replace(/Sprint \d$/, ''));
    expect(labels).toEqual([
      'Inicio',
      'Preferencias',
      'Ofertas',
      'Mis CVs',
      'Candidaturas',
      'Alertas',
      'Estadísticas',
    ]);
    expect(within(nav).queryByRole('button', { name: 'Administración' })).not.toBeInTheDocument();
    unmount();

    signedInAs({ ...fakeUser, role: 'admin' });
    renderWithProviders(<App />, { route: '/app' });
    const adminNav = await screen.findByRole('navigation', { name: 'Principal' });
    expect(await within(adminNav).findByRole('button', { name: 'Administración' })).toBeVisible();
  });
});
