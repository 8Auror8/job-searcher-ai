import { Navigate, Route, Routes } from 'react-router-dom';
import { RedirectIfAuthenticated, RequireAuth } from './auth/session';
import { AdminLayout, AdminUsersPage } from './pages/admin';
import { AdminLogsPage } from './pages/adminLogs';
import { AppLayout, ComingSoonPage, DashboardPage, RequireAdmin } from './pages/app';
import { CvEditorPage } from './pages/cvEditor';
import { CvsPage } from './pages/cvs';
import { JobsPage } from './pages/jobs';
import { PreferencesPage } from './pages/preferences';
import {
  ForgotPasswordPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
  AcceptInvitationPage,
  VerifyEmailPage,
} from './pages/auth';
import { LandingPage, NotFoundPage, PrivacyPage } from './pages/public';

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route
        path="/login"
        element={
          <RedirectIfAuthenticated>
            <LoginPage />
          </RedirectIfAuthenticated>
        }
      />
      <Route
        path="/register"
        element={
          <RedirectIfAuthenticated>
            <RegisterPage />
          </RedirectIfAuthenticated>
        }
      />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/accept-invitation" element={<AcceptInvitationPage />} />
      <Route
        path="/app"
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="cvs" element={<CvsPage />} />
        <Route path="cvs/:id" element={<CvEditorPage />} />
        <Route path="preferences" element={<PreferencesPage />} />
        <Route path="applications" element={<ComingSoonPage title="Candidaturas" />} />
        <Route path="alerts" element={<ComingSoonPage title="Alertas" />} />
        <Route path="stats" element={<ComingSoonPage title="Estadísticas" />} />
        <Route
          path="admin"
          element={
            <RequireAdmin>
              <AdminLayout />
            </RequireAdmin>
          }
        >
          <Route index element={<Navigate to="users" replace />} />
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="logs" element={<AdminLogsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/app" replace />} />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
