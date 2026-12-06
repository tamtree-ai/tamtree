/**
 * The one page in the product with no test at all, and the one every user meets
 * first. It renders outside `AppShell` (`App.tsx`), so none of the retrofit's
 * shell rules reach it — which is exactly why it went unlooked-at for so long.
 *
 * Three behaviours, all of them things a signed-out visitor can hit: the invite
 * branch changes what the page says it will do, a failed sign-in has to say so
 * without losing what was typed, and the submit button has to come back after a
 * failure or the second attempt is impossible.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LoginPage } from './LoginPage';

function stubLogin(response: { status: number; body: unknown }) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async () =>
      new Response(JSON.stringify(response.body), {
        status: response.status,
        headers: { 'Content-Type': 'application/json' },
      }),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(initialEntry = '/login') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <LoginPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function fillAndSubmit() {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'sam@acme.com' } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'hunter2hunter2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

afterEach(() => vi.unstubAllGlobals());

describe('LoginPage', () => {
  it('renders one <h1> and the fields, with no shell chrome around it', () => {
    stubLogin({ status: 200, body: {} });
    mount();

    // No `AppShell`, so nothing else can be putting a heading on this page.
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Welcome back');
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
  });

  it('says what signing in will do when an invite token is present', () => {
    stubLogin({ status: 200, body: {} });
    mount('/login?invite=tti_tok');

    // Signing in here does something a plain sign-in does not — it attaches this
    // account to someone else's workspace — so the page has to say so before it
    // happens, not after.
    expect(
      screen.getByText(/add this account to the workspace you were invited to/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/joining an existing workspace/i),
    ).toBeInTheDocument();
  });

  it('sends the invite token with the credentials', async () => {
    const fetchMock = stubLogin({ status: 200, body: {} });
    mount('/login?invite=tti_tok');
    fillAndSubmit();

    const loginCall = () =>
      fetchMock.mock.calls.find(([url]) => String(url).includes('/api/auth/login'));
    await waitFor(() => expect(loginCall()).toBeDefined());
    const body = JSON.parse(String((loginCall()![1] as RequestInit).body));
    expect(body.invite_token).toBe('tti_tok');
  });

  it('reports a rejected sign-in without clearing what was typed', async () => {
    // `api` reads the body's **`error`** key; anything else falls back to
    // `response.statusText`, which is empty for a hand-built `Response` — so a
    // wrongly-shaped stub renders an empty red box rather than failing loudly.
    stubLogin({
      status: 401,
      body: { error: { code: 'invalid_credentials', message: 'Email or password is incorrect.' } },
    });
    mount();
    fillAndSubmit();

    expect(await screen.findByText('Email or password is incorrect.')).toBeInTheDocument();
    // Retyping an email you already typed, because the page threw it away, is
    // the second-worst thing a login form can do after not saying what failed.
    expect(screen.getByLabelText('Email')).toHaveValue('sam@acme.com');
    // And the button comes back — `busy` left true means no second attempt.
    await waitFor(() => expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled());
  });

  describe('with a second factor', () => {
    function stubTwoSteps(verify: { status: number; body: unknown }) {
      const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
        async (input) => {
          const reply = String(input).includes('/api/auth/mfa/verify')
            ? verify
            : { status: 200, body: { mfa_required: true } };
          return new Response(JSON.stringify(reply.body), {
            status: reply.status,
            headers: { 'Content-Type': 'application/json' },
          });
        },
      );
      vi.stubGlobal('fetch', fetchMock);
      return fetchMock;
    }

    function verifyBody(fetchMock: ReturnType<typeof stubTwoSteps>) {
      const call = fetchMock.mock.calls.find(([url]) => String(url).includes('/mfa/verify'));
      return JSON.parse(String((call![1] as RequestInit).body));
    }

    it('asks for the code after a correct password and sends it with the invite', async () => {
      const fetchMock = stubTwoSteps({ status: 200, body: { id: 'u1', preferences: {} } });
      mount('/login?invite=tti_tok');
      fillAndSubmit();

      expect(
        await screen.findByRole('heading', { level: 1, name: 'Check your authenticator app' }),
      ).toBeInTheDocument();
      fireEvent.change(screen.getByLabelText('Code'), { target: { value: '123456' } });
      fireEvent.click(screen.getByRole('button', { name: 'Verify' }));

      await waitFor(() => expect(verifyBody(fetchMock)).toEqual({
        code: '123456',
        invite_token: 'tti_tok',
      }));
    });

    it('takes a recovery code instead, and says when a code is wrong', async () => {
      const fetchMock = stubTwoSteps({
        status: 401,
        body: { error: { code: 'unauthorized', message: 'That code is not right' } },
      });
      mount();
      fillAndSubmit();

      fireEvent.click(await screen.findByRole('button', { name: 'Use a recovery code instead' }));
      fireEvent.change(screen.getByLabelText('Recovery code'), {
        target: { value: 'abcde-fghjk' },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Verify' }));

      expect(await screen.findByText('That code is not right')).toBeInTheDocument();
      expect(verifyBody(fetchMock)).toEqual({ recovery_code: 'abcde-fghjk' });
      await waitFor(() => expect(screen.getByRole('button', { name: 'Verify' })).toBeEnabled());
    });
  });

  describe('with identity providers', () => {
    function stubProviders() {
      const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
        async (input) => {
          const url = String(input);
          const body = url.endsWith('/api/auth/providers')
            ? { items: [{ id: 'google', label: 'Google', icon: 'google' }] }
            : { authorize_url: 'https://accounts.example/authorize?x=1' };
          return new Response(JSON.stringify(body), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          });
        },
      );
      vi.stubGlobal('fetch', fetchMock);
      return fetchMock;
    }

    it('draws a button per provider and sends the browser there with the invite', async () => {
      const fetchMock = stubProviders();
      const assign = vi.fn();
      vi.stubGlobal('location', { ...window.location, assign });
      mount('/login?invite=tti_tok');

      fireEvent.click(await screen.findByRole('button', { name: 'Continue with Google' }));

      await waitFor(() => expect(assign).toHaveBeenCalledWith('https://accounts.example/authorize?x=1'));
      const start = fetchMock.mock.calls.find(([url]) =>
        String(url).includes('/api/auth/providers/google/login'),
      );
      expect(JSON.parse(String((start![1] as RequestInit).body))).toEqual({
        invite_token: 'tti_tok',
      });
      // The password form is still there.
      expect(screen.getByLabelText('Password')).toBeInTheDocument();
    });

    it('says why a provider sign-in came back refused', async () => {
      stubProviders();
      mount('/login?error=no_account');
      expect(
        await screen.findByText(/No account for this email. Ask a workspace owner/),
      ).toBeInTheDocument();
    });

    it('opens on the code step when a provider sign-in needs the second factor', async () => {
      stubProviders();
      mount('/login?step=mfa');
      expect(
        await screen.findByRole('heading', { level: 1, name: 'Check your authenticator app' }),
      ).toBeInTheDocument();
    });

    it('draws nothing extra when no provider is configured', async () => {
      stubLogin({ status: 200, body: { items: [] } });
      mount();
      await waitFor(() => expect(screen.queryByText(/or with your password/)).toBeNull());
      expect(screen.queryByRole('button', { name: /Continue with/ })).toBeNull();
    });
  });
});
