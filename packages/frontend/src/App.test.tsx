import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { App } from './App';
import { ToastProvider } from './components/ui';
import { withPermissions } from './test/permissions';

function renderAt(path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  // The sidebar remembers which nav groups are folded (lib/nav-groups), so a
  // test that opens one must not decide the next test's starting state.
  localStorage.clear();
});

describe('App', () => {
  it('renders the login page at /login', () => {
    renderAt('/login');
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
  });

  it('redirects a signed-out visitor to /login', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ error: { code: 'unauthorized', message: 'Sign in required' } }),
            { status: 401, headers: { 'Content-Type': 'application/json' } },
          ),
      ),
    );
    renderAt('/dashboard');
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('reaches the dashboard on the first login attempt after a 401 bounce', async () => {
    const user = withPermissions({
      id: 'u1',
      email: 'ada@example.com',
      name: 'Ada',
      workspace_id: 'ws1',
      workspace_name: "Ada's workspace",
      role: 'owner',
    });
    let signedIn = false;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/api/auth/login')) {
          signedIn = true;
          return new Response(JSON.stringify(user), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          });
        }
        if (url.includes('/api/insights/summary')) {
          return new Response(
            JSON.stringify({
              range_days: 30,
              totals: {
                runs: 0,
                succeeded: 0,
                failed: 0,
                cancelled: 0,
                active_flows: 0,
                cost_usd: 0,
                tokens_in: 0,
                tokens_out: 0,
              },
              daily: [],
              top_flows: [],
              quality: [],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (!signedIn) {
          return new Response(
            JSON.stringify({ error: { code: 'unauthorized', message: 'Sign in required' } }),
            { status: 401, headers: { 'Content-Type': 'application/json' } },
          );
        }
        return new Response(JSON.stringify(user), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );

    // Land on a protected route so the session query caches null before login.
    renderAt('/dashboard');
    const signIn = await screen.findByRole('button', { name: 'Sign in' });
    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'ada@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'hunter22' },
    });
    fireEvent.click(signIn);

    expect(await screen.findByRole('link', { name: 'Workflows' })).toBeInTheDocument();
  });

  it('shows the studio shell with the nav when signed in', async () => {
    const emptySummary = {
      range_days: 30,
      totals: {
        runs: 0,
        succeeded: 0,
        failed: 0,
        cancelled: 0,
        active_flows: 0,
        cost_usd: 0,
        tokens_in: 0,
        tokens_out: 0,
      },
      daily: [],
      top_flows: [],
      quality: [],
    };
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const body = String(input).includes('/api/insights/summary')
          ? emptySummary
          : withPermissions({
              id: 'u1',
              email: 'ada@example.com',
              name: 'Ada',
              workspace_id: 'ws1',
              workspace_name: "Ada's workspace",
              role: 'owner',
            });
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderAt('/dashboard');
    // The core loop is always expanded; Library, Set up and Improve fold, and
    // start folded (one open at a time), so their destinations arrive when opened.
    for (const label of ['Workflows', 'Agents', 'Trust', 'Assets', 'Runs', 'Settings']) {
      expect(await screen.findByRole('link', { name: label })).toBeInTheDocument();
    }
    for (const [group, labels] of [
      ['Library', ['Templates', 'Skills', 'Knowledge', 'Personas', 'Memory']],
      ['Set up', ['Tools & MCP', 'Credentials', 'Models', 'Extensions', 'Widgets']],
      ['Improve', ['Feedback', 'Evaluations']],
    ] as const) {
      fireEvent.click(screen.getByRole('button', { name: group }));
      for (const label of labels) {
        expect(await screen.findByRole('link', { name: label })).toBeInTheDocument();
      }
    }
    expect(screen.getByText('Ada')).toBeInTheDocument();
    expect(screen.getByText("Ada's workspace")).toBeInTheDocument();
  });

  it('redirects /plugins to /extensions (linked from docs, bookmarked by operators)', async () => {
    const user = withPermissions({
      id: 'u1',
      email: 'ada@example.com',
      name: 'Ada',
      workspace_id: 'ws1',
      workspace_name: "Ada's workspace",
      role: 'owner',
    });
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.includes('/api/auth/workspaces')
          ? { items: [], current_workspace_id: 'ws1' }
          : url.includes('/api/plugins') || url.includes('/api/extensions')
            ? { items: [] }
            : user;
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderAt('/plugins');
    /* Extensions sits in Set up, which is folded by default but locked open
       while you are on one of its pages (see `lib/nav-groups`). */
    await screen.findByRole('link', { name: 'Settings' });
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Extensions' })).toHaveAttribute(
        'aria-current',
        'page',
      );
    });
  });

  it('sends the old /tools?tab=credentials link to the Credentials page', async () => {
    const user = withPermissions({
      id: 'u1',
      email: 'ada@example.com',
      name: 'Ada',
      workspace_id: 'ws1',
      workspace_name: "Ada's workspace",
      role: 'owner',
    });
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.includes('/api/auth/workspaces')
          ? { items: [], current_workspace_id: 'ws1' }
          : url.includes('/api/credentials')
            ? { items: [] }
            : user;
        return new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderAt('/tools?tab=credentials');
    await screen.findByRole('link', { name: 'Settings' });
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Credentials' })).toHaveAttribute(
        'aria-current',
        'page',
      );
    });
    expect(screen.queryByRole('tab', { name: 'Tools & MCP' })).toBeNull();
  });
});
