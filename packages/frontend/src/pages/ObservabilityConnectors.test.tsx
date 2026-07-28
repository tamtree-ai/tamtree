/**
 * OB2-T13 — the workspace-connectors card.
 *
 * Two of these tests are about the card *not* being there: an install where the
 * operator never enabled workspace export, and a plan that withholds it. Both
 * arrive as HTTP statuses, and neither is a fault to render.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ObservabilityConnectors } from './ObservabilityConnectors';

const PRESETS = [
  {
    preset: 'langfuse',
    display_name: 'Langfuse',
    description: 'LLM observability.',
    endpoint_default: 'https://cloud.langfuse.com/api/public/otel',
    endpoint_editable: true,
    credential_type: 'basic_auth',
    docs_url: 'https://langfuse.com/docs',
    options: [
      { name: 'project_id', label: 'Project ID', required: false, placeholder: 'cm0…', help: '' },
    ],
    has_trace_url: true,
  },
  {
    preset: 'langsmith',
    display_name: 'LangSmith',
    description: 'LangChain tracing.',
    endpoint_default: 'https://api.smith.langchain.com/otel',
    endpoint_editable: true,
    credential_type: 'api_key',
    docs_url: 'https://docs.smith.langchain.com',
    options: [
      { name: 'project', label: 'Project', required: true, placeholder: 'default', help: '' },
    ],
    has_trace_url: false,
  },
];

const CONNECTOR = {
  id: 'c1',
  name: 'Our Langfuse',
  preset: 'langfuse',
  preset_display_name: 'Langfuse',
  endpoint_host: 'cloud.langfuse.com',
  credential_id: 'cred-1',
  options: { project_id: 'p1' },
  enabled: true,
  export_content: false,
  created_at: '2026-07-28T10:00:00Z',
  updated_at: '2026-07-28T10:00:00Z',
};

const HEALTH = [
  {
    id: 'c1',
    name: 'Our Langfuse',
    preset: 'langfuse',
    endpoint_host: 'cloud.langfuse.com',
    export_content: false,
    last_export_at: 1785120812,
    last_ok: true,
    last_error: null,
    spans_exported: 17,
  },
];

interface StubOptions {
  connectors?: unknown;
  health?: unknown;
  status?: number;
  test?: unknown;
}

function stubApi(opts: StubOptions = {}) {
  const calls: Array<{ url: string; method: string; body: unknown }> = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({
      url,
      method: init?.method ?? 'GET',
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
    });
    if (opts.status && url.includes('/api/observability/')) {
      return new Response(JSON.stringify({ error: { code: 'not_found', message: 'nope' } }), {
        status: opts.status,
        headers: { 'Content-Type': 'application/json' },
      });
    }
    let body: unknown = {};
    if (url.includes('/api/observability/presets')) body = PRESETS;
    else if (url.includes('/connectors/health')) body = opts.health ?? HEALTH;
    else if (url.match(/\/connectors\/[^/]+\/test/)) {
      body = opts.test ?? { sent: true, ok: true, error: null, reason: null };
    } else if (url.includes('/api/observability/connectors')) {
      body = opts.connectors ?? [CONNECTOR];
    } else if (url.includes('/api/credentials')) {
      body = {
        items: [
          { id: 'cred-1', name: 'Langfuse keys', type: 'basic_auth', has_secret: true },
          { id: 'cred-2', name: 'Some token', type: 'api_key', has_secret: true },
        ],
      };
    }
    return new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fetchMock);
  return calls;
}

function mount(capturePrompts = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ObservabilityConnectors capturePrompts={capturePrompts} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ObservabilityConnectors', () => {
  it('is absent when the operator has not enabled workspace export', async () => {
    stubApi({ status: 404 });
    const { container } = mount();

    await waitFor(() => expect(container.querySelector('[data-testid="workspace-connectors"]')).toBeNull());
    // Not an error state — the section simply does not exist here.
    expect(screen.queryByText(/could not|error|failed/i)).toBeNull();
  });

  it('is absent when the plan does not include it', async () => {
    stubApi({ status: 402 });
    const { container } = mount();

    await waitFor(() => expect(container.querySelector('[data-testid="workspace-connectors"]')).toBeNull());
    expect(screen.queryByText(/could not|error|failed/i)).toBeNull();
  });

  it('lists a connector by host and never shows a URL or a credential', async () => {
    stubApi();
    mount();

    expect(await screen.findByText('Our Langfuse')).toBeTruthy();
    const card = screen.getByTestId('workspace-connectors');
    expect(card.textContent).toContain('cloud.langfuse.com');
    // The server sends a host, not a URL, and an id, not a secret.
    expect(card.textContent).not.toMatch(/https?:\/\//);
    expect(card.textContent).not.toContain('cred-1');
  });

  it('shows per-connector export health', async () => {
    stubApi();
    mount();
    expect(await screen.findByText(/17 spans/)).toBeTruthy();
  });

  it('surfaces a failing connector without hiding the others', async () => {
    stubApi({
      health: [{ ...HEALTH[0], last_ok: false, last_error: 'connection refused' }],
    });
    mount();
    expect(await screen.findByText(/connection refused/)).toBeTruthy();
  });

  it('will not let prompt text be exported unless the workspace records it', async () => {
    stubApi();
    mount(false);

    const toggle = await screen.findByLabelText('Include prompt text');
    expect(toggle.getAttribute('disabled') !== null || toggle.getAttribute('data-disabled') !== null).toBe(
      true,
    );
    expect(screen.getByText(/Record prompts and replies/)).toBeTruthy();
  });

  it('allows the content toggle once the workspace records prompts', async () => {
    const calls = stubApi();
    mount(true);

    const toggle = await screen.findByLabelText('Include prompt text');
    fireEvent.click(toggle);

    await waitFor(() => {
      const patch = calls.find((call) => call.method === 'PATCH');
      expect(patch?.body).toEqual({ export_content: true });
    });
  });

  it('turns a connector off without deleting it', async () => {
    const calls = stubApi();
    mount();

    fireEvent.click(await screen.findByLabelText('Enabled'));

    await waitFor(() => {
      const patch = calls.find((call) => call.method === 'PATCH');
      expect(patch?.body).toEqual({ enabled: false });
    });
  });

  it('reports a test result in place', async () => {
    stubApi();
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Test' }));
    expect(await screen.findByText(/Delivered/)).toBeTruthy();
  });

  it('explains a not-yet-loaded connector rather than calling it broken', async () => {
    stubApi({ test: { sent: false, ok: null, error: null, reason: 'not_loaded' } });
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Test' }));
    expect(await screen.findByText(/within a minute/)).toBeTruthy();
  });

  it('builds a connector from a preset, defaulting the endpoint', async () => {
    const calls = stubApi({ connectors: [] });
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Add a platform' }));
    const endpoint = screen.getByLabelText('Endpoint') as HTMLInputElement;
    expect(endpoint.value).toBe('https://cloud.langfuse.com/api/public/otel');

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Mine' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add platform' }));

    await waitFor(() => {
      const post = calls.find((call) => call.method === 'POST');
      expect(post?.body).toMatchObject({ name: 'Mine', preset: 'langfuse' });
    });
  });

  it('offers only credentials the chosen preset can actually use', async () => {
    stubApi({ connectors: [] });
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Add a platform' }));
    // Langfuse needs a key pair; the api_key credential must not be offered.
    const picker = screen.getByLabelText('Credential');
    expect(picker.textContent).toContain('Langfuse keys');
    expect(picker.textContent).not.toContain('Some token');

    fireEvent.change(screen.getByLabelText('Platform'), { target: { value: 'langsmith' } });
    expect(screen.getByLabelText('Credential').textContent).toContain('Some token');
  });

  it('asks for the options the chosen preset declares', async () => {
    stubApi({ connectors: [] });
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Add a platform' }));
    expect(screen.getByLabelText(/Project ID/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText('Platform'), { target: { value: 'langsmith' } });
    // LangSmith's project is required, so it is not labelled optional.
    expect(screen.getByLabelText('Project')).toBeTruthy();
  });

  it('shows the server’s refusal when an endpoint is rejected', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST') {
        return new Response(
          JSON.stringify({
            error: { code: 'validation_error', message: 'endpoint is blocked by the egress policy' },
          }),
          { status: 422, headers: { 'Content-Type': 'application/json' } },
        );
      }
      let body: unknown = {};
      if (url.includes('/presets')) body = PRESETS;
      else if (url.includes('/connectors/health')) body = [];
      else if (url.includes('/connectors')) body = [];
      else if (url.includes('/credentials')) body = { items: [] };
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Add a platform' }));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Bad' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add platform' }));

    expect(await screen.findByText(/blocked by the egress policy/)).toBeTruthy();
  });
});
