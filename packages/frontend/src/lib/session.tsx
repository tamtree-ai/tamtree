/**
 * Session state over `/api/auth/*` (P2.2): `useSession` caches the current
 * user; `RequireSession` gates every studio route behind `/login`.
 */

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Navigate, Outlet, useLocation } from 'react-router';

import { api, ApiError } from './api';

export interface SessionUser {
  id: string;
  email: string;
  name: string;
  workspace_id: string;
  workspace_name: string;
  role: string;
}

export function useSession() {
  return useQuery<SessionUser | null>({
    queryKey: ['session'],
    retry: false,
    staleTime: 60_000,
    queryFn: async () => {
      try {
        return await api<SessionUser>('/api/auth/me');
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          return null;
        }
        throw error;
      }
    },
  });
}

export function useSessionActions() {
  const queryClient = useQueryClient();
  return {
    async login(email: string, password: string, inviteToken?: string): Promise<void> {
      const user = await api<SessionUser>('/api/auth/login', {
        method: 'POST',
        body: { email, password, ...(inviteToken ? { invite_token: inviteToken } : {}) },
      });
      // Seed the cache directly: invalidateQueries only refetches *active*
      // queries, and the session query isn't mounted on /login — navigating
      // would race the redirect guard against a stale cached null.
      queryClient.setQueryData(['session'], user);
    },
    async register(
      name: string,
      email: string,
      password: string,
      inviteToken?: string,
    ): Promise<void> {
      const user = await api<SessionUser>('/api/auth/register', {
        method: 'POST',
        body: { name, email, password, ...(inviteToken ? { invite_token: inviteToken } : {}) },
      });
      queryClient.setQueryData(['session'], user);
    },
    async logout(): Promise<void> {
      await api('/api/auth/logout', { method: 'POST' });
      queryClient.setQueryData(['session'], null);
    },
  };
}

export function RequireSession() {
  const { data: user, isLoading } = useSession();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center text-ink-3">Loading…</div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
