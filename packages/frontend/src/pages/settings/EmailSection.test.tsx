import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../../components/ui';
import { EmailSection } from './EmailSection';

const EMPTY = {
  configured: false,
  host: '',
  port: 587,
  security: 'starttls',
  username: '',
  has_password: false,
  from_name: '',
  from_address: '',
  updated_at: null,
  allowed_ports: [25, 465, 587, 2525],
};

function renderWith(settings: Record<string, unknown>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () =>
        new Response(JSON.stringify(settings), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
    ),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <EmailSection />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('EmailSection', () => {
  it('asks for a server when there is none at all', async () => {
    renderWith({ ...EMPTY, instance_fallback: false });
    expect(await screen.findByText('Not set up')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send test email' })).toBeDisabled();
  });

  it('says the installation’s server is in use, and lets an admin test it', async () => {
    renderWith({ ...EMPTY, instance_fallback: true, instance_from_address: 'ops@example.com' });
    expect(await screen.findByText('Using this installation’s mail server')).toBeInTheDocument();
    expect(screen.getByText(/ops@example\.com/)).toBeInTheDocument();
    expect(screen.queryByText('Not set up')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send test email' })).toBeEnabled();
  });
});
