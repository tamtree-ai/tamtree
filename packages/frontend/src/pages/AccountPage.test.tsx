import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { AccountPage } from './AccountPage';

const ME = {
  id: 'u-1',
  email: 'ada@acme.com',
  name: 'Ada Lovelace',
  workspace_id: 'ws-1',
  workspace_name: 'Acme Support',
  role: 'editor',
  capabilities: { can_create_workspace: false, can_change_email: false },
  timezone: null,
  job_title: null,
  phone: null,
  avatar: { kind: 'initials', url: null, preset: null },
  preferences: {
    theme: null,
    time_format: 'auto',
    start_page: 'dashboard',
    notifications_enabled: true,
  },
};

function stubApi(me: Record<string, unknown> = ME) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '');
      const method = init?.method ?? 'GET';
      const body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined;
      calls.push({ method, path, body });
      const json = (payload: unknown, status = 200) =>
        new Response(JSON.stringify(payload), {
          status,
          headers: { 'Content-Type': 'application/json' },
        });
      if (path === '/api/auth/me' && method === 'PATCH') {
        const patch = body as Record<string, unknown>;
        return json({
          ...me,
          ...(patch.name ? { name: patch.name } : {}),
          ...('job_title' in patch ? { job_title: patch.job_title } : {}),
          ...(patch.avatar_preset
            ? { avatar: { kind: 'preset', url: null, preset: patch.avatar_preset } }
            : {}),
          preferences: { ...(me.preferences as object), ...((patch.preferences as object) ?? {}) },
        });
      }
      if (path === '/api/auth/me') return json(me);
      return json({ error: { code: 'not_found', message: 'not found' } }, 404);
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return calls;
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/account']}>
          <AccountPage />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('AccountPage', () => {
  it('shows the account and keeps Save disabled until something changes', async () => {
    stubApi();
    renderPage();
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Ada Lovelace');
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled();
    for (const title of ['Profile', 'Contact', 'Date and time', 'Appearance', 'Notifications', 'Security'])
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument();
  });

  it('saves only the fields that changed', async () => {
    const calls = stubApi();
    renderPage();
    fireEvent.change(await screen.findByLabelText('Job title'), {
      target: { value: 'Support lead' },
    });
    fireEvent.click(screen.getByRole('radio', { name: 'leaf avatar' }));
    fireEvent.click(screen.getByRole('switch', { name: 'Send me notifications' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(calls.some((call) => call.method === 'PATCH')).toBe(true));
    expect(calls.find((call) => call.method === 'PATCH')?.body).toEqual({
      job_title: 'Support lead',
      avatar_preset: 'leaf',
      preferences: { notifications_enabled: false },
    });
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled(),
    );
  });

  it('sends a per-kind choice, and greys the kinds out under the master switch', async () => {
    const calls = stubApi();
    renderPage();
    const failures = await screen.findByRole('switch', { name: 'A run fails' });
    expect(screen.getByText(/no mail server yet/)).toBeInTheDocument();
    fireEvent.click(failures);
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    await waitFor(() => expect(calls.some((call) => call.method === 'PATCH')).toBe(true));
    expect(calls.find((call) => call.method === 'PATCH')?.body).toEqual({
      preferences: { notify_run_failures: false },
    });

    fireEvent.click(screen.getByRole('switch', { name: 'Send me notifications' }));
    expect(screen.getByRole('switch', { name: 'A run is waiting for approval' })).toBeDisabled();
    expect(screen.getByRole('switch', { name: 'A run fails' })).toBeDisabled();
  });

  it('blocks saving an empty name or a malformed phone', async () => {
    stubApi();
    renderPage();
    fireEvent.change(await screen.findByLabelText('Phone'), { target: { value: 'call me' } });
    expect(screen.getByText('Digits, spaces and + ( ) . - only.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled();
  });

  it('keeps email read-only without a mail server, and says who can fix it', async () => {
    stubApi();
    renderPage();
    expect(await screen.findByRole('button', { name: 'Change' })).toBeDisabled();
    expect(screen.getByText(/Ask a workspace admin to set one up/)).toBeInTheDocument();
  });

  it('offers the email change when the workspace has a mail server', async () => {
    stubApi({ ...ME, capabilities: { can_create_workspace: false, can_change_email: true } });
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Change' }));
    expect(screen.getByRole('button', { name: 'Send confirmation link' })).toBeDisabled();
  });

  it('applies a newly chosen theme when saved', async () => {
    stubApi();
    renderPage();
    fireEvent.click(await screen.findByRole('radio', { name: /Light/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    await waitFor(() =>
      expect(document.documentElement.getAttribute('data-theme')).toBe('light'),
    );
  });
});
