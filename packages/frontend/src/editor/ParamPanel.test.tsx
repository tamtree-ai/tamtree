import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { isFieldVisible, ParamPanel, parseJsonParam } from './ParamPanel';
import {
  DEFAULT_NODE_SETTINGS,
  type NodeInstance,
  type NodeManifest,
  type ParamField,
} from './types';

function panel(params: ParamField[], values: Record<string, unknown> = {}, upstream: string[] = []) {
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
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
  );
  const result = render(
    <QueryClientProvider client={client}>
      <ParamPanel
        instance={instance}
        manifest={manifest}
        upstreamNames={upstream}
        onChange={onChange}
      />
    </QueryClientProvider>,
  );
  return { ...result, onChange };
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

  it('reports edits to text fields via onChange', () => {
    const { onChange } = panel([FIELDS.string]);
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'hello' } });
    expect(onChange).toHaveBeenCalledWith('name', 'hello');
  });

  it('lists upstream step names as expression hints on text fields', () => {
    panel([FIELDS.string], {}, ['Tidy order data', 'Fetch orders']);
    expect(screen.getByText(/Tidy order data · Fetch orders/)).toBeInTheDocument();
  });

  it('renders a dynamic (load_options) select with a loading placeholder', () => {
    panel([FIELDS.load_options]);
    expect(screen.getByText(/loading choices/i)).toBeInTheDocument();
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
});

describe('json param commit', () => {
  it('parses valid JSON into a real value', () => {
    expect(parseJsonParam('{"greeting": "hello"}')).toEqual({ greeting: 'hello' });
    expect(parseJsonParam('[1, 2]')).toEqual([1, 2]);
  });

  it('keeps invalid JSON and expressions as the raw string', () => {
    expect(parseJsonParam('{"mid-edit":')).toBe('{"mid-edit":');
    expect(parseJsonParam('{{ $json.total }}')).toBe('{{ $json.total }}');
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
