import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Credential } from '../lib/credentials';
import type { Extension, ExtensionManifest, ProbeResult } from '../lib/extensions';
import type { ParamField } from '../editor/types';
import { ExtensionConfigForm, type ExtensionConfigValue } from './ExtensionConfigForm';
import { LOAD_OPTIONS_METHODS } from './fields/paramFields';
import acmeTickets from './__fixtures__/acme-tickets.extension.json';

function manifest(overrides: Partial<ExtensionManifest> = {}): ExtensionManifest {
  return {
    name: 'acmevector',
    display_name: 'AcmeVector',
    description: "Acme's hosted vector store.",
    icon: null,
    tier: 'code',
    group_label: 'Bring your own',
    badges: [],
    params: [],
    credentials: [],
    supports_probe: false,
    docs_url: null,
    ...overrides,
  };
}

function extension(overrides: Partial<ExtensionManifest> = {}): Extension {
  return {
    name: 'acmevector',
    family: 'vector_stores',
    tier: overrides.tier ?? 'code',
    manifest: manifest(overrides),
    declared: true,
    capabilities: null,
    plugin: 'tamtree-acme',
    enabled: true,
  };
}

interface FormOptions {
  credentials?: Credential[];
  value?: ExtensionConfigValue;
  /** A partial `ProbeResult` — the server always sends every key, but a test
   *  naming only the ones it cares about reads better. */
  probe?: Partial<ProbeResult> & { ok: boolean; detail: string };
}

function form(ext: Extension, options: FormOptions = {}) {
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/probe')) {
      return json(options.probe ?? { ok: true, detail: 'connected', capabilities: null });
    }
    if (url.endsWith('/api/credentials')) return json({ items: options.credentials ?? [] });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);

  const onChange = vi.fn();
  const value = options.value ?? { config: {}, credentials: {} };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const result = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ExtensionConfigForm extension={ext} value={value} onChange={onChange} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...result, onChange, fetchMock };
}

afterEach(() => {
  vi.unstubAllGlobals();
  for (const key of Object.keys(LOAD_OPTIONS_METHODS)) delete LOAD_OPTIONS_METHODS[key];
});

const FIELDS: Record<string, ParamField> = {
  string: { name: 'endpoint', label: 'Endpoint', type: 'string' },
  secret: { name: 'api_key', label: 'API key', type: 'string' },
  number: { name: 'timeout', label: 'Timeout', type: 'number', default: 30 },
  boolean: { name: 'tls', label: 'Use TLS', type: 'boolean', default: true },
  options: {
    name: 'mode',
    label: 'Mode',
    type: 'options',
    options: [
      { value: 'fast', label: 'Fast' },
      { value: 'exact', label: 'Exact' },
    ],
  },
  multi: {
    name: 'regions',
    label: 'Regions',
    type: 'multi_options',
    options: [{ value: 'eu', label: 'EU' }],
  },
  json: { name: 'headers', label: 'Headers', type: 'json' },
};

describe('ExtensionConfigForm', () => {
  it('renders a control for every ParamField type the manifest declares', () => {
    form(extension({ params: Object.values(FIELDS) }));
    expect(screen.getByLabelText('Endpoint')).toBeInTheDocument();
    expect(screen.getByLabelText('Timeout')).toHaveAttribute('type', 'number');
    expect(screen.getByLabelText('Use TLS')).toBeInTheDocument();
    expect(screen.getByLabelText('Mode')).toBeInTheDocument();
    expect(screen.getByLabelText('EU')).toBeInTheDocument();  // multi_options checkbox
    expect(screen.getByText('Headers')).toBeInTheDocument();
  });

  it('masks a secret-shaped field', () => {
    form(extension({ params: [FIELDS.secret] }));
    expect(screen.getByLabelText('API key')).toHaveAttribute('type', 'password');
  });

  it('honours display_options.show', () => {
    const params: ParamField[] = [
      FIELDS.options,
      {
        name: 'ef_search',
        label: 'ef_search',
        type: 'number',
        display_options: { show: { mode: ['exact'] } },
      },
    ];
    const hidden = form(extension({ params }));
    expect(screen.queryByLabelText('ef_search')).not.toBeInTheDocument();
    hidden.unmount();

    form(extension({ params }), { value: { config: { mode: 'exact' }, credentials: {} } });
    expect(screen.getByLabelText('ef_search')).toBeInTheDocument();
  });

  it('resolves a load_options_method through the shared registry', async () => {
    LOAD_OPTIONS_METHODS.listIndexes = () =>
      Promise.resolve([{ value: 'prod', label: 'prod-index' }]);
    form(
      extension({
        params: [{ name: 'index', label: 'Index', type: 'options', load_options_method: 'listIndexes' }],
      }),
    );
    // Radix keeps the list unmounted until opened; the trigger dropping its
    // "Loading choices…" placeholder is what says the fetch resolved.
    await waitFor(() =>
      expect(screen.queryByText(/loading choices/i)).not.toBeInTheDocument(),
    );
  });

  it('renders a credential slot per manifest requirement', async () => {
    form(extension({ credentials: [{ type: 'api_key' }] }), {
      credentials: [
        {
          id: 'cred-1',
          name: 'Acme prod',
          type: 'api_key',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        } as Credential,
      ],
    });
    await waitFor(() => expect(screen.getAllByLabelText('api_key').length).toBeGreaterThan(0));
  });

  it('offers Test connection only when the manifest declares supports_probe', () => {
    const without = form(extension({ params: [FIELDS.string] }));
    expect(screen.queryByRole('button', { name: /test connection/i })).not.toBeInTheDocument();
    without.unmount();

    form(extension({ params: [FIELDS.string], supports_probe: true }));
    expect(screen.getByRole('button', { name: /test connection/i })).toBeInTheDocument();
  });

  it('probes with the candidate config before anything is saved', async () => {
    const { fetchMock } = form(extension({ params: [FIELDS.string], supports_probe: true }), {
      value: { config: { endpoint: 'https://acme.example' }, credentials: {} },
    });
    fireEvent.click(screen.getByRole('button', { name: /test connection/i }));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/connected/i));
    const probeCall = fetchMock.mock.calls.find((call) => String(call[0]).includes('/probe'));
    expect(probeCall?.[0]).toBe('/api/extensions/vector_stores/acmevector/probe');
    expect(JSON.parse(String((probeCall?.[1] as RequestInit).body))).toEqual({
      config: { endpoint: 'https://acme.example' },
      credential_id: null,
    });
  });

  it('reports a failed probe rather than a silent green tick', async () => {
    form(extension({ supports_probe: true }), {
      probe: { ok: false, detail: 'name or service not known' },
    });
    fireEvent.click(screen.getByRole('button', { name: /test connection/i }));
    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(/could not connect/i),
    );
  });

  it('labels the tier as provenance for both tiers', () => {
    const code = form(extension());
    expect(screen.getByText('Plugin')).toBeInTheDocument();
    code.unmount();

    form(extension({ tier: 'declarative' }));
    expect(screen.getByText('No-code')).toBeInTheDocument();
  });

  it('reports edits up without holding its own copy of the config', () => {
    const { onChange } = form(extension({ params: [FIELDS.string] }));
    fireEvent.change(screen.getByLabelText('Endpoint'), {
      target: { value: 'https://acme.example' },
    });
    expect(onChange).toHaveBeenCalledWith({
      config: { endpoint: 'https://acme.example' },
      credentials: {},
    });
  });

  // G12 — the visible payoff of G9, against the shipped declarative reference.
  //
  // `acme-tickets` is a YAML file in examples/packages with no Python and no
  // frontend code of its own. Its add-source form renders here purely from the
  // manifest the server materializes, which is the whole claim of the
  // declarative tier: a third party ships a source and the studio can configure
  // it without a release.
  //
  // The fixture is generated from that YAML, not hand-written;
  // `test_declarative_example_reference.py::test_the_frontend_fixture_matches_the_shipped_resource`
  // fails if the two drift. Regenerate it rather than editing it.
  describe('the shipped declarative reference', () => {
    it('renders its whole form with no source-specific code', () => {
      form(acmeTickets as unknown as Extension);
      expect(screen.getByLabelText('API host')).toBeInTheDocument();
      expect(screen.getByLabelText('Project key')).toBeInTheDocument();
      // Declared in YAML, bound at install — the picker, not a typed-in secret.
      expect(screen.getByText(/api_key/i)).toBeInTheDocument();
      expect(screen.getByText('No-code')).toBeInTheDocument();
    });

    it('carries its declared defaults into the config it reports up', () => {
      const { onChange } = form(acmeTickets as unknown as Extension);
      fireEvent.change(screen.getByLabelText('Project key'), { target: { value: 'OPS' } });
      expect(onChange).toHaveBeenCalledWith({
        config: { project: 'OPS' },
        credentials: {},
      });
    });

    it('offers a probe — the runtime is the prober for a declarative source (H4)', () => {
      // G9 punted on this and the assertion here recorded the punt. H4 reverses
      // it: the shipped resource's manifest declares `supports_probe`, and the
      // button appears through the same manifest-driven path a code extension
      // uses. No declarative branch in this component.
      form(acmeTickets as unknown as Extension);
      expect(screen.getByRole('button', { name: /test connection/i })).toBeInTheDocument();
    });

    it('shows the records a declarative probe came back with', async () => {
      // "Connected." cannot tell an author whether `record_path` found the right
      // thing. The records can, which is the point of the declarative probe.
      form(acmeTickets as unknown as Extension, {
        probe: {
          ok: true,
          detail: '',
          capabilities: null,
          status: 200,
          record_count_on_page: 2,
          sample_records: [{ id: 1, subject: 'Printer on fire' }, { id: 2 }],
        },
      });
      fireEvent.click(screen.getByRole('button', { name: /test connection/i }));
      await waitFor(() =>
        expect(screen.getByText(/2 records on the first page/i)).toBeInTheDocument(),
      );
      expect(screen.getByText(/Printer on fire/)).toBeInTheDocument();
    });

    it('shows no record panel for a code-tier probe, which returns none', async () => {
      form(extension({ supports_probe: true }), {
        probe: { ok: true, detail: 'connected', capabilities: null },
      });
      fireEvent.click(screen.getByRole('button', { name: /test connection/i }));
      await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/connected/i));
      expect(screen.queryByText(/on the first page/i)).toBeNull();
    });
  });
});
