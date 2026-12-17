import { api, json } from './client';

export interface AdminStats {
  total: number;
  verified: number;
  active_last_30_days: number;
  deactivated: number;
  pending_invitations: number;
  admins: number;
}

export interface AdminUser {
  id: string;
  email: string;
  role: 'user' | 'admin';
  is_verified: boolean;
  is_active: boolean;
  pending_invitation: boolean;
  created_at: string;
  last_login_at: string | null;
  cv_count: number;
}

export interface AdminUserPage {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
}

export const ADMIN_PAGE_SIZE = 20;

export const adminApi = {
  stats: () => api<AdminStats>('/admin/stats'),
  users: (q: string, page: number) =>
    api<AdminUserPage>(
      `/admin/users?${new URLSearchParams({ q, page: String(page), page_size: String(ADMIN_PAGE_SIZE) })}`,
    ),
  invite: (email: string) => api<AdminUser>('/admin/users', { method: 'POST', ...json({ email }) }),
  resendInvitation: (id: string) => api<void>(`/admin/users/${id}/invitation`, { method: 'POST' }),
  setActive: (id: string, active: boolean) =>
    api<AdminUser>(`/admin/users/${id}/${active ? 'activate' : 'deactivate'}`, { method: 'POST' }),
  remove: (id: string) => api<void>(`/admin/users/${id}`, { method: 'DELETE' }),
};
