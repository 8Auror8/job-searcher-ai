import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { App } from '../App';
import type { AdminUser } from '../api/admin';
import { apiError, fakeUser, mockApi, renderWithProviders } from '../test/utils';

const admin = { ...fakeUser, email: 'admin@example.com', role: 'admin' as const };
const stats = {
  total: 3,
  verified: 2,
  active_last_30_days: 2,
  deactivated: 0,
  pending_invitations: 1,
  admins: 1,
};
const ana: AdminUser = {
  id: 'u-ana',
  email: 'ana@example.com',
  role: 'user',
  is_verified: true,
  is_active: true,
  pending_invitation: false,
  created_at: '2026-12-01T10:00:00Z',
  last_login_at: '2026-12-15T10:00:00Z',
  cv_count: 2,
};
const adminRow: AdminUser = { ...ana, id: 'u-admin', email: admin.email, role: 'admin' };

function adminApiMock(calls: { method: string; url: string }[] = []) {
  return mockApi((url, init) => {
    const method = (init.method ?? 'GET').toUpperCase();
    calls.push({ method, url });
    if (url === '/api/users/me') return { status: 200, body: admin };
    if (url === '/api/admin/stats') return { status: 200, body: stats };
    if (url.startsWith('/api/admin/users?'))
      return { status: 200, body: { items: [adminRow, ana], total: 2, page: 1, page_size: 20 } };
    if (url === '/api/admin/users' && method === 'POST') {
      const { email } = JSON.parse(String(init.body)) as { email: string };
      if (email === 'ana@example.com') return apiError('email_taken', 409);
      return { status: 201, body: { ...ana, id: 'u-new', email, pending_invitation: true } };
    }
    if (url === '/api/admin/users/u-ana/deactivate')
      return { status: 200, body: { ...ana, is_active: false } };
    if (url === '/api/admin/users/u-ana' && method === 'DELETE') return { status: 204 };
    return apiError('not_found', 404);
  });
}

describe('admin section', () => {
  it('is hidden from normal users, even by URL', async () => {
    mockApi((url) =>
      url === '/api/users/me' ? { status: 200, body: fakeUser } : apiError('forbidden', 403),
    );
    renderWithProviders(<App />, { route: '/app/admin' });
    expect(await screen.findByRole('heading', { name: /Hola/ })).toBeVisible();
    expect(screen.queryByRole('link', { name: 'Administración' })).not.toBeInTheDocument();
  });

  it('shows the totals and the accounts, with admins protected', async () => {
    adminApiMock();
    renderWithProviders(<App />, { route: '/app/admin' });
    expect(await screen.findByRole('link', { name: 'Administración' })).toBeVisible();
    expect(await screen.findByText('Invitaciones pendientes')).toBeVisible();
    const rows = await screen.findAllByRole('listitem');
    const adminItem = rows.find((r) => within(r).queryByText(admin.email))!;
    expect(within(adminItem).getByText('Protegida')).toBeVisible();
    expect(within(adminItem).queryByRole('button')).not.toBeInTheDocument();
  });

  it('invites a user and explains a duplicate', async () => {
    const calls: { method: string; url: string }[] = [];
    adminApiMock(calls);
    renderWithProviders(<App />, { route: '/app/admin' });
    const field = await screen.findByPlaceholderText('email@ejemplo.com');

    await userEvent.type(field, 'ana@example.com');
    await userEvent.click(screen.getByRole('button', { name: 'Enviar invitación' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Ya existe una cuenta');

    await userEvent.clear(field);
    await userEvent.type(field, 'nuevo@example.com');
    await userEvent.click(screen.getByRole('button', { name: 'Enviar invitación' }));
    expect(await screen.findByText('Invitación enviada a nuevo@example.com.')).toBeVisible();
  });

  it('deactivates, and deletes only after typing the email', async () => {
    const calls: { method: string; url: string }[] = [];
    adminApiMock(calls);
    renderWithProviders(<App />, { route: '/app/admin' });
    const row = (await screen.findAllByRole('listitem')).find((r) =>
      within(r).queryByText(ana.email),
    )!;

    await userEvent.click(within(row).getByRole('button', { name: 'Desactivar' }));
    expect(await screen.findByText(/ya no puede entrar/)).toBeVisible();

    await userEvent.click(within(row).getByRole('button', { name: 'Eliminar' }));
    const confirm = within(row).getByRole('button', { name: 'Eliminar definitivamente' });
    expect(confirm).toBeDisabled();
    await userEvent.type(within(row).getByLabelText(/para confirmar/), 'ANA@example.com');
    await userEvent.click(confirm);
    expect(await screen.findByText(/Se ha eliminado la cuenta ana@example.com/)).toBeVisible();
    await waitFor(() =>
      expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/admin/users/u-ana')).toBe(
        true,
      ),
    );
  });
});

describe('invitation link', () => {
  it('lets the invited person choose a password', async () => {
    const fetchSpy = mockApi((url) =>
      url === '/api/auth/invitation/accept'
        ? { status: 200, body: { message: 'ok' } }
        : apiError('not_authenticated', 401),
    );
    renderWithProviders(<App />, { route: '/accept-invitation?token=abc123abc123' });
    expect(await screen.findByRole('heading', { name: 'Elige tu contraseña' })).toBeVisible();
    await userEvent.type(screen.getByLabelText('Nueva contraseña'), 'correct horse battery');
    await userEvent.type(screen.getByLabelText('Repite la contraseña'), 'correct horse battery');
    await userEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' }));
    expect(await screen.findByText(/Tu cuenta ya está activa/)).toBeVisible();
    expect(fetchSpy.mock.calls.some((c) => c[0] === '/api/auth/invitation/accept')).toBe(true);
  });
});
