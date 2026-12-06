/**
 * The account page's sign-in pieces: turning the second factor on (password,
 * QR code, first code, recovery codes shown once) and off, and the linked
 * identity providers with link and unlink.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../ui';
import { LinkedAccountsSection, SecondFactorRow } from './SignInSecurity';

type Reply = { status?: number; body: unknown };
type Routes = Record<string, Reply | ((init?: RequestInit) => Reply)>;

function stub(routes: Routes) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      const key = Object.keys(routes).find((k) => k === `${method} ${new URL(url, 'http://x').pathname}`);
      if (!key) throw new Error(`unexpected ${method} ${url}`);
      const route = routes[key]!;
      const reply = typeof route === 'function' ? route(init) : route;
      const status = reply.status ?? 200;
      return new Response(status === 204 ? null : JSON.stringify(reply.body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ToastProvider>{node}</ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

const CODES = Array.from({ length: 10 }, (_, i) => `abcd${i}-efgh${i}`);

describe('SecondFactorRow', () => {
  it('turns the factor on: password, QR code and key, first code, recovery codes', async () => {
    let enabled = false;
    stub({
      'GET /api/auth/mfa': () => ({
        body: enabled
          ? { enabled: true, enabled_at: '2026-12-06T10:00:00Z', recovery_codes_left: 10 }
          : { enabled: false, enabled_at: null, recovery_codes_left: 0 },
      }),
      'POST /api/auth/mfa/totp/start': (init) => {
        expect(JSON.parse(String(init!.body))).toEqual({ password: 'my password!' });
        return {
          body: {
            secret: 'JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP',
            otpauth_uri: 'otpauth://totp/Tamtree%3Aada%40acme.test?secret=JBSWY3DPEHPK3PXP',
          },
        };
      },
      'POST /api/auth/mfa/totp/confirm': (init) => {
        expect(JSON.parse(String(init!.body))).toEqual({ code: '123456' });
        enabled = true;
        return { body: { recovery_codes: CODES } };
      },
    });
    mount(<SecondFactorRow />);

    // The button waits for the status to load.
    await screen.findByText(/^Off\./);
    fireEvent.click(screen.getByRole('button', { name: 'Turn on' }));
    fireEvent.change(screen.getByLabelText('Your password'), {
      target: { value: 'my password!' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    expect(
      await screen.findByRole('img', { name: 'QR code for your authenticator app' }),
    ).toBeInTheDocument();
    expect(screen.getByText('JBSW Y3DP EHPK 3PXP JBSW Y3DP EHPK 3PXP')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Code from the app'), { target: { value: '123456' } });
    const dialog = screen.getByRole('dialog');
    fireEvent.click(
      screen.getAllByRole('button', { name: 'Turn on' }).find((b) => dialog.contains(b))!,
    );

    const list = await screen.findByRole('list', { name: 'Recovery codes' });
    expect(list.querySelectorAll('li')).toHaveLength(10);
    fireEvent.click(screen.getByRole('button', { name: 'I’ve saved them' }));
    expect(await screen.findByText(/On since .* 10 recovery codes left\./)).toBeInTheDocument();
  });

  it('turns the factor off with the password and says when it is wrong', async () => {
    let calls = 0;
    stub({
      'GET /api/auth/mfa': {
        body: { enabled: true, enabled_at: '2026-12-01T10:00:00Z', recovery_codes_left: 7 },
      },
      'POST /api/auth/mfa/disable': () =>
        ++calls === 1
          ? {
              status: 403,
              body: { error: { code: 'forbidden', message: 'Enter your password or a current code' } },
            }
          : { status: 204, body: null },
    });
    mount(<SecondFactorRow />);

    expect(await screen.findByText(/7 recovery codes left/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Turn off' }));
    fireEvent.change(screen.getByLabelText('Your password'), { target: { value: 'wrong one!' } });
    const confirm = () =>
      screen.getAllByRole('button', { name: 'Turn off' }).find((b) => b.closest('[role="dialog"]'))!;
    fireEvent.click(confirm());
    expect(await screen.findByText('Enter your password or a current code')).toBeInTheDocument();
    fireEvent.click(confirm());
    await waitFor(() => expect(calls).toBe(2));
  });
});

describe('LinkedAccountsSection', () => {
  it('draws nothing when no provider is configured and nothing is linked', async () => {
    const fetchMock = stub({
      'GET /api/auth/providers': { body: { items: [] } },
      'GET /api/auth/identities': { body: { items: [], has_password: true } },
    });
    mount(<LinkedAccountsSection />);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(screen.queryByText('Sign-in methods')).toBeNull();
  });

  it('lists linked accounts, links another and unlinks one', async () => {
    const assign = vi.fn();
    vi.stubGlobal('location', { ...window.location, assign });
    let unlinked = false;
    stub({
      'GET /api/auth/providers': {
        body: {
          items: [
            { id: 'google', label: 'Google', icon: 'google' },
            { id: 'github', label: 'GitHub', icon: 'github' },
          ],
        },
      },
      'GET /api/auth/identities': () => ({
        body: {
          has_password: true,
          items: unlinked
            ? []
            : [
                {
                  id: 'i-1',
                  provider: 'google',
                  issuer: 'https://accounts.google.com',
                  email_at_link: 'ada@acme.test',
                  linked_at: '2026-12-06T10:00:00Z',
                  last_login_at: null,
                },
              ],
        },
      }),
      'POST /api/auth/providers/github/link': {
        body: { authorize_url: 'https://github.example/login/oauth/authorize?x' },
      },
      'DELETE /api/auth/identities/i-1': () => {
        unlinked = true;
        return { status: 204, body: null };
      },
    });
    mount(<LinkedAccountsSection />);

    expect(await screen.findByText(/ada@acme\.test/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Link Google' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Link GitHub' }));
    await waitFor(() =>
      expect(assign).toHaveBeenCalledWith('https://github.example/login/oauth/authorize?x'),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Unlink' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(
      screen.getAllByRole('button', { name: 'Unlink' }).find((b) => dialog.contains(b))!,
    );
    await waitFor(() => expect(screen.queryByText(/ada@acme\.test/)).toBeNull());
  });

  it('keeps the last way in when the account has no password', async () => {
    stub({
      'GET /api/auth/providers': { body: { items: [{ id: 'google', label: 'Google', icon: 'google' }] } },
      'GET /api/auth/identities': {
        body: {
          has_password: false,
          items: [
            {
              id: 'i-1',
              provider: 'google',
              issuer: 'https://accounts.google.com',
              email_at_link: 'ada@acme.test',
              linked_at: '2026-12-06T10:00:00Z',
              last_login_at: null,
            },
          ],
        },
      },
    });
    mount(<LinkedAccountsSection />);
    expect(await screen.findByRole('button', { name: 'Unlink' })).toBeDisabled();
  });
});
