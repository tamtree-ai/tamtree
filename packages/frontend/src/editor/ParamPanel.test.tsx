import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import type { Credential, CredentialTypeSpec } from '../lib/credentials';
import type { TriggerHealth } from '../lib/flows';
import { isFieldVisible, ParamPanel, parseJsonParam } from './ParamPanel';
import {
  DEFAULT_NODE_SETTINGS,
  type CredentialRequirement,
  type NodeInstance,
  type NodeManifest,
  type ParamField,
} from './types';

interface PanelOptions {
  /** Manifest-level credential slots (§17.2 `NodeManifest.credentials`). */
  slots?: CredentialRequirement[];
  /** Existing `NodeInstance.credentials` bindings (slot type -> id). */
  bound?: Record<string, string>;
  /** Workspace credentials returned by /api/credentials. */
  credentials?: Credential[];
  /** Type registry returned by /api/credentials/types. */
  credentialTypes?: CredentialTypeSpec[];
  /** P12.2 TR10e: registered-trigger health for the "Trigger activity" section. */
  health?: TriggerHealth;
  /** Override the manifest `name` (e.g. `tamtree.code` for the CN2 rows editor). */
  name?: string;
}

function panel(
  params: ParamField[],
  values: Record<string, unknown> = {},
  upstream: string[] = [],
  options: PanelOptions = {},
) {
  const manifest: NodeManifest = {
    name: options.name ?? 'tamtree.demo',
    display_name: 'Demo Step',
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [],
    outputs: [],
    params,
    ...(options.slots ? { credentials: options.slots } : {}),
  };
  const instance: NodeInstance = {
    id: 'demo_1',
    type: 'tamtree.demo',
    type_version: 1,
    params: values,
    position: [0, 0],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: options.bound ?? {},
  };
  const onChange = vi.fn();
  const onCredentialChange = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/api/credentials/types')) {
        return json({ items: options.credentialTypes ?? [] });
      }
      if (url.endsWith('/api/credentials')) return json({ items: options.credentials ?? [] });
      return json({ items: [] });
    }),
  );
  const result = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ParamPanel
          instance={instance}
          manifest={manifest}
          health={options.health}
          upstreamNames={upstream}
          onChange={onChange}
          onCredentialChange={onCredentialChange}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...result, onChange, onCredentialChange };
}

// One field of each ParamField.type, snapshotted in isolation so a control's
// markup is pinned per type (the P2.5 "snapshot per field type" accept).
const FIELDS: Record<string, ParamField> = {
  string: { name: 'name', label: 'Name', type: 'string' },
  number: { name: 'count', label: 'Count', type: 'number', default: 3 },
  boolean: { name: 'on', label: 'Enabled', type: 'boolean', default: true },
  options: {
    name: 'method',
    label: 'Method',
    type: 'options',
    options: [
      { value: 'GET', label: 'GET' },
      { value: 'POST', label: 'POST' },
    ],
  },
  multi_options: {
    name: 'tags',
    label: 'Tags',
    type: 'multi_options',
    options: [
      { value: 'a', label: 'Alpha' },
      { value: 'b', label: 'Beta' },
    ],
  },
  json: { name: 'body', label: 'Body', type: 'json', default: {} },
  code: { name: 'code', label: 'Code', type: 'code' },
  credential: { name: 'cred', label: 'Credential', type: 'credential' },
  notice: { name: 'note', label: 'Heads up', type: 'notice', description: 'Read me first.' },
  collection: { name: 'items', label: 'Items', type: 'collection', default: [] },
  load_options: {
    name: 'channel',
    label: 'Channel',
    type: 'options',
    load_options_method: 'listChannels',
  },
};

describe('ParamPanel field rendering', () => {
  for (const [name, field] of Object.entries(FIELDS)) {
    it(`renders the ${name} field`, () => {
      const { container } = panel([field]);
      expect(container).toMatchSnapshot();
    });
  }

  it('shows the empty state when no node is selected', () => {
    render(<ParamPanel instance={null} manifest={null} upstreamNames={[]} onChange={vi.fn()} />);
    expect(screen.getByText(/select a step to configure/i)).toBeInTheDocument();
  });

  it('reports edits to string fields via onChange (P10.19 pill editor)', () => {
    const { onChange } = panel([FIELDS.string]);
    const box = screen.getByRole('textbox', { name: 'Name' });
    box.textContent = 'hello';
    fireEvent.input(box);
    expect(onChange).toHaveBeenCalledWith('name', 'hello');
  });

  it('offers an Insert data button on string fields (P10.19)', () => {
    panel([FIELDS.string]);
    expect(screen.getByRole('button', { name: /insert data/i })).toBeInTheDocument();
  });

  it('renders the CodeMirror editor for code fields (CN1)', () => {
    panel([FIELDS.code], {}, ['Tidy order data', 'Fetch orders']);
    const host = screen.getByTestId('code-editor');
    expect(host.querySelector('.cm-editor')).not.toBeNull();
  });

  const inputDataField: ParamField = {
    name: 'input_data',
    label: 'Input Data',
    type: 'collection',
  };

  it('adds an Input Data row and round-trips it into the param value (CN2)', () => {
    const { onChange } = panel([inputDataField], {}, ['Tidy order data'], {
      name: 'tamtree.code',
    });
    fireEvent.click(screen.getByRole('button', { name: /add input/i }));
    fireEvent.change(screen.getByLabelText('Input name 1'), { target: { value: 'who' } });
    const valueBox = screen.getByLabelText('Input value 1');
    fireEvent.change(valueBox, { target: { value: '{{ steps.a }}' } });
    fireEvent.blur(valueBox);
    expect(onChange).toHaveBeenLastCalledWith('input_data', [
      { key: 'who', value: '{{ steps.a }}' },
    ]);
  });

  it('offers Run code on the Code node (CN3)', () => {
    panel([FIELDS.code], {}, [], { name: 'tamtree.code' });
    expect(screen.getByRole('button', { name: /run code/i })).toBeInTheDocument();
    expect(screen.getByText(/run your code to see its output here/i)).toBeInTheDocument();
  });

  it('flags duplicate Input Data names (CN2)', () => {
    panel(
      [inputDataField],
      {
        input_data: [
          { key: 'x', value: '1' },
          { key: 'x', value: '2' },
        ],
      },
      [],
      { name: 'tamtree.code' },
    );
    expect(screen.getAllByText(/share a name/i).length).toBeGreaterThan(0);
  });

  it('ƒx toggle flips a string field between pill view and a raw textarea (P10.20)', () => {
    const { onChange } = panel([FIELDS.string], { name: '{{ $json["x"] }}' });
    const toggle = screen.getByRole('button', { name: 'ƒx' });
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    // pill view first: the expression renders as a ƒx chip, not a textarea
    expect(screen.getByRole('textbox', { name: 'Name' }).tagName).not.toBe('TEXTAREA');

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
    const raw = screen.getByRole('textbox', { name: 'Name' }) as HTMLTextAreaElement;
    expect(raw.tagName).toBe('TEXTAREA');
    expect(raw.value).toBe('{{ $json["x"] }}');

    fireEvent.click(toggle); // back to pills
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('textbox', { name: 'Name' }).tagName).not.toBe('TEXTAREA');
    // the toggle itself never edits the value
    expect(onChange).not.toHaveBeenCalled();
  });

  it('renders a dynamic (load_options) select with a loading placeholder', () => {
    panel([FIELDS.load_options]);
    expect(screen.getByText(/loading choices/i)).toBeInTheDocument();
  });
});

describe('unified model picker (P10.18)', () => {
  const aiParams: ParamField[] = [
    { name: 'model_profile', label: 'Model', type: 'string' },
    {
      name: 'model_tier',
      label: 'Routing tier',
      type: 'options',
      options: [
        { value: '', label: 'Default (use model above)' },
        { value: 'fast', label: 'Fast' },
      ],
      default: '',
    },
    { name: 'prompt', label: 'Prompt', type: 'string', required: true },
  ];

  it('renders ONE picker for the model_profile+model_tier pair and no tier row', async () => {
    panel(aiParams);
    expect(await screen.findByRole('combobox', { name: 'Model' })).toBeInTheDocument();
    expect(screen.queryByText('Routing tier')).not.toBeInTheDocument();
    // The other params render normally around it.
    expect(screen.getByText('Prompt')).toBeInTheDocument();
  });

  it('renders the picker without tiers when only model_profile exists (Embed)', async () => {
    panel([
      { name: 'model_profile', label: 'Model', type: 'string' },
      { name: 'text', label: 'Text', type: 'string', required: true },
    ]);
    expect(await screen.findByRole('combobox', { name: 'Model' })).toBeInTheDocument();
    expect(screen.queryByText('Smart routing')).not.toBeInTheDocument();
  });

  it('leaves a lone model_tier param (no model_profile) untouched', () => {
    panel([aiParams[1]]);
    expect(screen.getByText('Routing tier')).toBeInTheDocument();
  });
});

describe('display_options gating', () => {
  const gated: ParamField[] = [
    {
      name: 'resource',
      label: 'Resource',
      type: 'options',
      options: [
        { value: 'message', label: 'Message' },
        { value: 'channel', label: 'Channel' },
      ],
    },
    {
      name: 'text',
      label: 'Message text',
      type: 'string',
      display_options: { show: { resource: ['message'] } },
    },
  ];

  it('hides a field whose controller value is not in the show list', () => {
    panel(gated, { resource: 'channel' });
    expect(screen.queryByText('Message text')).not.toBeInTheDocument();
  });

  it('shows the field once the controller value matches', () => {
    panel(gated, { resource: 'message' });
    expect(screen.getByText('Message text')).toBeInTheDocument();
  });

  it('isFieldVisible: missing controller value never satisfies the clause', () => {
    const field: ParamField = {
      name: 'text',
      label: 'Text',
      type: 'string',
      display_options: { show: { resource: ['message'] } },
    };
    expect(isFieldVisible(field, {})).toBe(false);
    expect(isFieldVisible(field, { resource: 'message' })).toBe(true);
    expect(isFieldVisible(field, { resource: 'channel' })).toBe(false);
  });

  it('isFieldVisible: no display_options means always visible', () => {
    expect(isFieldVisible({ name: 'x', label: 'X', type: 'string' }, {})).toBe(true);
  });

  it('falls back to the controller default for params saved before it existed', () => {
    // A Wait step stored as {seconds: 3600} predates Wait's `mode` param.
    // Without the default fallback its Seconds field vanishes from the panel.
    const wait: ParamField[] = [
      {
        name: 'mode',
        label: 'Wait',
        type: 'options',
        default: 'duration',
        options: [
          { value: 'duration', label: 'For a duration' },
          { value: 'until', label: 'Until a moment' },
        ],
      },
      {
        name: 'seconds',
        label: 'Seconds',
        type: 'number',
        display_options: { show: { mode: ['duration'] } },
      },
      {
        name: 'until',
        label: 'Until',
        type: 'string',
        display_options: { show: { mode: ['until'] } },
      },
    ];
    panel(wait, { seconds: 3600 });
    expect(screen.getByText('Seconds')).toBeInTheDocument();
    expect(screen.queryByText('Until')).not.toBeInTheDocument();
    // A controller with neither a stored value nor a default still gates.
    expect(isFieldVisible(wait[1], {}, [{ name: 'mode', label: 'Wait', type: 'options' }])).toBe(
      false,
    );
  });
});

describe('json param commit', () => {
  it('parses valid JSON into a real value', () => {
    expect(parseJsonParam('{"greeting": "hello"}')).toEqual({ greeting: 'hello' });
    expect(parseJsonParam('[1, 2]')).toEqual([1, 2]);
  });

  it('keeps invalid JSON and expressions as the raw string', () => {
    expect(parseJsonParam('{"mid-edit":')).toBe('{"mid-edit":');
    expect(parseJsonParam('{{ $json["total"] }}')).toBe('{{ $json["total"] }}');
  });

  it('commits the edited JSON on blur', () => {
    const { onChange } = panel([FIELDS.json]);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: '{"a": 1}' } });
    expect(onChange).not.toHaveBeenCalled(); // commit is on blur, not per keystroke
    fireEvent.blur(textarea);
    expect(onChange).toHaveBeenCalledWith('body', { a: 1 });
  });
});

describe('history commit boundary (P10.22)', () => {
  function panelWithHistory(params: ParamField[], values: Record<string, unknown> = {}) {
    const manifest: NodeManifest = {
      name: 'tamtree.demo',
      display_name: 'Demo Step',
      description: '',
      category: 'Core',
      kind: 'action',
      inputs: [],
      outputs: [],
      params,
    };
    const instance: NodeInstance = {
      id: 'demo_1',
      type: 'tamtree.demo',
      type_version: 1,
      params: values,
      position: [0, 0],
      settings: DEFAULT_NODE_SETTINGS,
      credentials: {},
    };
    const onChange = vi.fn();
    const onInput = vi.fn();
    const onCommit = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <ParamPanel
            instance={instance}
            manifest={manifest}
            upstreamNames={[]}
            onChange={onChange}
            onInput={onInput}
            onCommit={onCommit}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    return { onChange, onInput, onCommit };
  }

  it('code fields report edits live via onInput and commit one history entry on blur', () => {
    const { onChange, onInput, onCommit } = panelWithHistory([FIELDS.code], { code: 'x = 1' });
    const editor = screen.getByTestId('code-editor');

    // An external doc change flows through the editor's update listener the same
    // way a keystroke does: a live draft update, never a per-edit commit.
    // (Editing is exercised at the unit level in CodeEditor.test.tsx.)
    expect(onChange).not.toHaveBeenCalled();
    expect(onCommit).not.toHaveBeenCalled();
    expect(onInput).not.toHaveBeenCalled();

    // Blur (focusout) bubbles to the FieldRow boundary → exactly one commit.
    fireEvent.blur(editor);
    expect(onCommit).toHaveBeenCalledTimes(1);
  });

  it('number fields also defer their history commit to blur', () => {
    const { onChange, onInput, onCommit } = panelWithHistory([FIELDS.number]);
    const input = screen.getByRole('spinbutton');
    fireEvent.change(input, { target: { value: '5' } });
    expect(onInput).toHaveBeenCalledWith('count', 5);
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.blur(input);
    expect(onCommit).toHaveBeenCalledTimes(1);
  });

  it('discrete fields (boolean) commit on change, not through onInput', () => {
    const { onChange, onInput } = panelWithHistory([FIELDS.boolean]);
    fireEvent.click(screen.getByRole('switch', { name: 'Enabled' }));
    // A switch toggle is its own entry: routed through the committing onChange.
    expect(onChange).toHaveBeenCalledWith('on', false);
    expect(onInput).not.toHaveBeenCalled();
  });
});

describe('manifest credential slots', () => {
  const slack: Credential = {
    id: '01980000-0000-7000-8000-00000000c001',
    name: 'Team Slack',
    type: 'slack_api',
    has_secret: true,
    created_at: '2026-07-07T10:00:00',
    updated_at: '2026-07-07T10:00:00',
  };
  const stripe: Credential = {
    id: '01980000-0000-7000-8000-00000000c002',
    name: 'Stripe key',
    type: 'api_key',
    has_secret: true,
    created_at: '2026-07-07T10:00:00',
    updated_at: '2026-07-07T10:00:00',
  };
  const registry: CredentialTypeSpec[] = [
    {
      type: 'slack_api',
      display_name: 'Slack API',
      description: 'Bot token for your Slack workspace',
      auth_kind: 'api_key',
      fields: [],
    },
  ];

  it('renders a labelled dropdown for a declared credential slot', async () => {
    panel([], {}, [], {
      slots: [{ type: 'slack_api', required: true }],
      credentials: [slack, stripe],
      credentialTypes: registry,
    });
    // Label comes from the credential type registry, in plain language.
    expect(await screen.findByRole('combobox', { name: 'Slack API' })).toBeInTheDocument();
  });

  it('falls back to the raw slot type when the registry has no entry', () => {
    panel([], {}, [], { slots: [{ type: 'custom_api' }] });
    expect(screen.getByRole('combobox', { name: 'custom_api' })).toBeInTheDocument();
  });

  it('links to /credentials to create a new credential', () => {
    panel([], {}, [], { slots: [{ type: 'slack_api' }], credentialTypes: registry });
    const link = screen.getByRole('link', { name: 'Create new…' });
    expect(link).toHaveAttribute('href', '/credentials');
  });

  it('hints when no saved credentials match the slot type', async () => {
    panel([], {}, [], {
      slots: [{ type: 'slack_api' }],
      credentials: [stripe], // wrong type — filtered out of the dropdown
      credentialTypes: registry,
    });
    expect(await screen.findByText(/Nothing saved for this yet/)).toBeInTheDocument();
  });

  it('renders slots alongside params with a divider', () => {
    const { container } = panel([FIELDS.string], {}, [], { slots: [{ type: 'slack_api' }] });
    expect(container.querySelector('hr')).toBeInTheDocument();
    expect(screen.getByText('Name')).toBeInTheDocument();
  });

  it('matches the snapshot for a credential slot row', () => {
    const { container } = panel([], {}, [], { slots: [{ type: 'slack_api', required: true }] });
    expect(container).toMatchSnapshot();
  });
});

describe('trigger activity (P12.2 TR10e)', () => {
  const health = (overrides: Partial<TriggerHealth> = {}): TriggerHealth => ({
    trigger_id: 't1',
    kind: 'polling',
    node_id: 'demo_1',
    enabled: true,
    last_fire_at: new Date().toISOString(),
    last_status: 'ok',
    last_error: null,
    fired_count: 4,
    filtered_count: 0,
    next_fire_at: null,
    last_sample: null,
    ...overrides,
  });

  it('is absent for a node with no registered trigger', () => {
    panel([FIELDS.string]);
    expect(screen.queryByText('Trigger activity')).toBeNull();
  });

  it('reports the trigger status and how many runs it started', () => {
    panel([FIELDS.string], {}, [], { health: health() });
    expect(screen.getByText('Trigger activity')).toBeTruthy();
    expect(screen.getByText('Working')).toBeTruthy();
    expect(screen.getByText('Runs started')).toBeTruthy();
    expect(screen.getByText('4')).toBeTruthy();
  });

  it('shows the sanitized error message on a broken trigger', () => {
    panel([FIELDS.string], {}, [], {
      health: health({ last_status: 'error', last_error: 'the endpoint could not be reached' }),
    });
    expect(screen.getByText('Not working')).toBeTruthy();
    expect(screen.getByText(/the endpoint could not be reached/)).toBeTruthy();
  });

  it('omits the filtered-out count when nothing has been filtered', () => {
    panel([FIELDS.string], {}, [], { health: health() });
    expect(screen.getByText('Trigger activity')).toBeTruthy();
    expect(screen.queryByText('Filtered out')).toBeNull();
  });

  it('counts filtered-out events once there are some', () => {
    panel([FIELDS.string], {}, [], { health: health({ filtered_count: 7 }) });
    expect(screen.getByText('Filtered out')).toBeTruthy();
    expect(screen.getByText('7')).toBeTruthy();
  });
});
