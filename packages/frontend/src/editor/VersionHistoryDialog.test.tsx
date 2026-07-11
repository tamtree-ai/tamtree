import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '../lib/api';
import { VersionHistoryDialog } from './VersionHistoryDialog';
import { DEFAULT_NODE_SETTINGS, type FlowDefinition, type NodeInstance } from './types';
import * as flows from '../lib/flows';

vi.mock('../lib/flows', () => ({
  listFlowVersions: vi.fn(),
  getFlowVersion: vi.fn(),
  rollbackFlowVersion: vi.fn(),
}));

const node = (id: string, overrides: Partial<NodeInstance> = {}): NodeInstance => ({
  id,
  type: 'tamtree.noop',
  type_version: 1,
  params: {},
  position: [0, 0],
  settings: DEFAULT_NODE_SETTINGS,
  credentials: {},
  ...overrides,
});

const def = (nodes: NodeInstance[]): FlowDefinition => ({
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes,
  connections: [],
  nodes_in_order: nodes.map((n) => n.id),
});

const V1_DEF = def([node('a')]);
const V2_DEF = def([node('a'), node('b', { params: { name: 'Send email' } })]);

const versions: flows.FlowVersion[] = [
  {
    version: 2,
    status: 'published',
    eval_score: 0.94,
    published_by: 'user-1',
    published_at: '2026-07-10T10:00:00Z',
    created_at: '2026-07-10T10:00:00Z',
    active: true,
  },
  {
    version: 1,
    status: 'published',
    eval_score: null,
    published_by: null,
    published_at: '2026-07-01T10:00:00Z',
    created_at: '2026-07-01T10:00:00Z',
    active: false,
  },
];

function setup(overrides: Partial<Parameters<typeof VersionHistoryDialog>[0]> = {}) {
  vi.mocked(flows.listFlowVersions).mockResolvedValue({ items: versions });
  vi.mocked(flows.getFlowVersion).mockImplementation((_id, version) =>
    Promise.resolve({
      ...versions.find((v) => v.version === version)!,
      definition: version === 2 ? V2_DEF : V1_DEF,
    }),
  );
  const props = {
    flowId: 'flow-1',
    currentDraft: null,
    onClose: vi.fn(),
    onRolledBack: vi.fn(),
    ...overrides,
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <VersionHistoryDialog {...props} />
    </QueryClientProvider>,
  );
  return props;
}

afterEach(() => vi.clearAllMocks());

describe('VersionHistoryDialog', () => {
  it('renders the version list with plain-language status chips', async () => {
    setup();
    expect(await screen.findByRole('button', { name: /^v2/ })).toBeInTheDocument();
    expect(screen.getByText('Live')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^v1/ })).toBeInTheDocument();
    expect(screen.getByText('Published')).toBeInTheDocument();
    // Gate score shown when present.
    expect(screen.getByText('94%')).toBeInTheDocument();
  });

  it('renders diff entries when a version is selected', async () => {
    setup();
    fireEvent.click(await screen.findByRole('button', { name: /^v1/ }));
    // v1 diffed against the live version (v2) drops the "Send email" step.
    expect(await screen.findByText(/Removed step “Send email”/)).toBeInTheDocument();
  });

  it('rolls back and fires onRolledBack + onClose', async () => {
    vi.mocked(flows.rollbackFlowVersion).mockResolvedValue({} as flows.StudioFlow);
    const props = setup();
    fireEvent.click(await screen.findByText('Roll back to this version'));
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(flows.rollbackFlowVersion).toHaveBeenCalledWith('flow-1', 1));
    await waitFor(() => expect(props.onRolledBack).toHaveBeenCalledTimes(1));
    expect(props.onClose).toHaveBeenCalledTimes(1);
  });

  it('shows a friendly message when rollback is rejected with a 409', async () => {
    vi.mocked(flows.rollbackFlowVersion).mockRejectedValue(
      new ApiError(409, { code: 'conflict', message: 'not published' }),
    );
    const props = setup();
    fireEvent.click(await screen.findByText('Roll back to this version'));
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByText(/isn’t the last one that passed its gate/)).toBeInTheDocument();
    expect(props.onRolledBack).not.toHaveBeenCalled();
  });
});
