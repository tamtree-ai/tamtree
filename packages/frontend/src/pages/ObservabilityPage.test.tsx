import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { withPermissions } from '../test/permissions';
import { ObservabilityPage } from './ObservabilityPage';

const STATUS = {
  traces: {
    exporter: 'otlp',
    endpoint_host: 'collector.example.com:4318',
    last_export_at: 1785120812,
    last_ok: true,
    last_error: null,
    spans_exported: 42,
    content_enabled: false,
  },
  metrics: { prometheus: true },
  capture: { prompts_enabled: false, retention_days: 30 },
};

const NOT_CONFIGURED = {
  ...STATUS,
  traces: {
    exporter: '',
    endpoint_host: '',
    last_export_at: null,
    last_ok: null,
    last_error: null,
    spans_exported: 0,
    content_enabled: false,
  },
};

function stubApi(
  opts: {
    status?: unknown;
    config?: unknown;
    role?: string;
    testTrace?: unknown;
  } = {},
) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input) => {
      const url = String(input);
      let body: unknown = {};
      if (url.includes('/api/auth/me')) body = withPermissions({ id: 'u1', email: 'a@b.c', role: opts.role ?? 'admin' });
      else if (url.includes('/api/observability/status')) body = opts.status ?? STATUS;
      else if (url.includes('/api/observability/test-trace')) {
        body = opts.testTrace ?? { sent: true, ok: true, error: null, reason: null };
      } else if (url.includes('/api/observability/config')) {
        body = opts.config ?? { capture_prompts: false, retention_days: 30 };
      }
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/settings/observability']}>
        <ObservabilityPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ObservabilityPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi();
    mount();
    await screen.findByText('collector.example.com:4318');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('shows where traces go, host only — never a full URL', async () => {
    stubApi();
    mount();

    expect(await screen.findByText('collector.example.com:4318')).toBeTruthy();
    expect(screen.getByText('otlp')).toBeTruthy();
    expect(screen.getByText('42')).toBeTruthy();
    // The server strips scheme and path because they carry credentials. Scoped
    // to the live status: the operator recipes below are meant to show URLs.
    const live = screen.getByTestId('trace-status');
    expect(live.textContent).not.toMatch(/https?:\/\//);
    expect(within(live).queryByText(/Bearer|authorization|api-key/i)).toBeNull();
  });

  it('reads "not configured" as the intended default, not a fault', async () => {
    stubApi({ status: NOT_CONFIGURED });
    mount();

    expect(
      await screen.findByText('Traces stay on this machine until your operator connects a platform.'),
    ).toBeTruthy();
    // D7: this state is fine by design, so it wears no status colour.
    const message = screen.getByText(/Traces stay on this machine/);
    expect(message.className).not.toMatch(/critical|warning/);
  });

  it('says prompt text stays put until the operator opts in twice', async () => {
    stubApi();
    mount();
    expect(
      await screen.findByText(/only counts, costs and timings are exported/),
    ).toBeTruthy();
  });

  it('saves a capture toggle only once something changed', async () => {
    const fetchMock = stubApi();
    mount();
    await screen.findByText('collector.example.com:4318');

    // Nothing edited yet — saving would write back what is already stored.
    expect((screen.getByText('Save changes') as HTMLButtonElement).disabled).toBe(true);

    fireEvent.click(screen.getByRole('switch'));
    expect((screen.getByText('Save changes') as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(screen.getByText('Save changes'));

    await vi.waitFor(() => {
      const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
      expect(put).toBeTruthy();
      expect(JSON.parse(String(put?.[1]?.body))).toEqual({
        capture_prompts: true,
        retention_days: 30,
      });
    });
  });

  it('lets a viewer read the settings but not change them', async () => {
    stubApi({ role: 'viewer' });
    mount();
    await screen.findByText('collector.example.com:4318');

    expect(screen.getByText('Only an admin can change these settings.')).toBeTruthy();
    expect((screen.getByRole('switch') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByText('Save changes')).toBeNull();
    // The test trace is an admin action too — it pushes data to the collector.
    expect(screen.queryByText('Send a test trace')).toBeNull();
  });

  it('reports a delivered test trace', async () => {
    stubApi();
    mount();
    await screen.findByText('collector.example.com:4318');

    fireEvent.click(screen.getByText('Send a test trace'));

    expect(await screen.findByText(/Test trace delivered/)).toBeTruthy();
  });

  it('explains a test trace with nowhere to go, without calling it an error', async () => {
    stubApi({
      status: NOT_CONFIGURED,
      testTrace: { sent: false, ok: null, error: null, reason: 'not_configured' },
    });
    mount();
    await screen.findByText(/Traces stay on this machine/);

    fireEvent.click(screen.getByText('Send a test trace'));

    expect(await screen.findByText(/connect a platform first/)).toBeTruthy();
  });

  it('surfaces a collector that refused the last export', async () => {
    stubApi({
      status: {
        ...STATUS,
        traces: { ...STATUS.traces, last_ok: false, last_error: 'connection refused' },
      },
    });
    mount();

    expect(await screen.findByText('connection refused')).toBeTruthy();
    expect(screen.getByText('— failed')).toBeTruthy();
  });

  it('offers the operator recipes from the user guide', async () => {
    stubApi();
    mount();
    await screen.findByText('collector.example.com:4318');

    expect(screen.getByText('Langfuse')).toBeTruthy();
    expect(screen.getByText('Datadog')).toBeTruthy();
    expect(screen.getByText(/OTEL_TRACES_EXPORTER=otlp/)).toBeTruthy();
  });
});
