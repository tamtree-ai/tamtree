import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '../lib/api';
import { VersionHistoryDialog } from './VersionHistoryDialog';
import { DEFAULT_NODE_SETTINGS, type FlowDefinition, type NodeInstance } from './types';
import * as flows from '../lib/flows';
import * as evals from '../lib/evals';
import { MemoryRouter } from 'react-router';

vi.mock('../lib/flows', () => ({
  listFlowVersions: vi.fn(),
  getFlowVersion: vi.fn(),
  rollbackFlowVersion: vi.fn(),
}));
vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  getFlowSuites: vi.fn(),
  triggerEvalRunOn: vi.fn(),
  getEvalRun: vi.fn(),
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
    note: 'First cut: refunds under 50 approve themselves',
  },
];

const ownSuite = {
  own: { suite: { id: 'suite-1', name: 'Tests' }, cases: [{ id: 'c1' }, { id: 'c2' }] },
  shared: [],
} as unknown as evals.FlowSuites;

function setup(
  overrides: Partial<Parameters<typeof VersionHistoryDialog>[0]> = {},
  withCases = false,
) {
  vi.mocked(flows.listFlowVersions).mockResolvedValue({ items: versions });
  vi.mocked(evals.getFlowSuites).mockResolvedValue(
    withCases ? ownSuite : ({ own: null, shared: [] } as unknown as evals.FlowSuites),
  );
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
      <MemoryRouter>
        <VersionHistoryDialog {...props} />
      </MemoryRouter>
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
    // C1: the publisher's note, when there is one.
    expect(screen.getByTestId('version-note')).toHaveTextContent(
      'First cut: refunds under 50 approve themselves',
    );
  });

  it('renders diff entries when a version is selected', async () => {
    setup();
    fireEvent.click(await screen.findByRole('button', { name: /^v1/ }));
    // v1 diffed against the live version (v2) drops the "Send email" step.
    expect(await screen.findByText(/Removed step “Send email”/)).toBeInTheDocument();
  });

  it('republishes and fires onRolledBack + onClose', async () => {
    vi.mocked(flows.rollbackFlowVersion).mockResolvedValue({} as flows.StudioFlow);
    const props = setup();
    // Only an older published version can be republished — not the live one.
    expect(await screen.findAllByRole('button', { name: /^Republish v/ })).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Republish v1' }));
    expect(screen.getByText('Republish v1 through its gate?')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Republish v1' }));
    await waitFor(() => expect(flows.rollbackFlowVersion).toHaveBeenCalledWith('flow-1', 1));
    await waitFor(() => expect(props.onRolledBack).toHaveBeenCalledTimes(1));
    expect(props.onClose).toHaveBeenCalledTimes(1);
  });

  it('shows a friendly message when rollback is rejected with a 409', async () => {
    vi.mocked(flows.rollbackFlowVersion).mockRejectedValue(
      new ApiError(409, { code: 'conflict', message: 'not published' }),
    );
    const props = setup();
    fireEvent.click(await screen.findByRole('button', { name: 'Republish v1' }));
    fireEvent.click(screen.getByRole('button', { name: 'Republish v1' }));
    expect(await screen.findByText(/never passed its gate/)).toBeInTheDocument();
    expect(props.onRolledBack).not.toHaveBeenCalled();
  });

  /* Version clarity B2: Restore to draft publishes nothing, and any version is
     a source — the live one, and a gate-failed one (to fix it). */
  it('offers Restore to draft on every version, gate-failed included', async () => {
    vi.mocked(flows.listFlowVersions).mockResolvedValue({
      items: [{ ...versions[0], version: 3, status: 'blocked', active: false }, ...versions],
    });
    const onRestoreVersion = vi.fn().mockResolvedValue(undefined);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    vi.mocked(evals.getFlowSuites).mockResolvedValue({ own: null } as unknown as evals.FlowSuites);
    vi.mocked(flows.getFlowVersion).mockResolvedValue({ ...versions[1], definition: V1_DEF });
    render(
      <QueryClientProvider client={client}>
        <VersionHistoryDialog
          flowId="flow-1"
          currentDraft={null}
          onClose={vi.fn()}
          onRolledBack={vi.fn()}
          onRestoreVersion={onRestoreVersion}
        />
      </QueryClientProvider>,
    );
    expect(await screen.findAllByRole('button', { name: 'Restore to draft' })).toHaveLength(3);
    // Republish keeps the published-only rule: not v3 (blocked), not v2 (live).
    expect(screen.queryByRole('button', { name: 'Republish v3' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Republish v2' })).toBeNull();
  });

  it('restores a version into the draft after a confirm that says what is kept', async () => {
    const onRestoreVersion = vi.fn().mockResolvedValue(undefined);
    const props = setup({ onRestoreVersion, draftHasChanges: true, hasChildren: true });
    const [, v1Restore] = await screen.findAllByRole('button', { name: 'Restore to draft' });
    fireEvent.click(v1Restore);
    const ask = screen.getByText(
      'Replace the draft with v1? Nothing is published. Your current draft is kept in Draft history. Child workflows keep their own drafts.',
    );
    fireEvent.click(within(ask.parentElement!).getByRole('button', { name: 'Restore to draft' }));
    await waitFor(() => expect(onRestoreVersion).toHaveBeenCalledWith(1));
    await waitFor(() => expect(props.onClose).toHaveBeenCalledTimes(1));
    expect(flows.rollbackFlowVersion).not.toHaveBeenCalled();
  });

  it('runs the flow’s own test cases on a version and says how they did (B7)', async () => {
    vi.mocked(evals.triggerEvalRunOn).mockResolvedValue({ id: 'er-1' } as evals.EvalRun);
    vi.mocked(evals.getEvalRun).mockResolvedValue({
      id: 'er-1',
      status: 'succeeded',
      flow_version: 1,
      results: [{ passed: true }, { passed: false }],
    } as unknown as evals.EvalRunDetail);
    setup({}, true);
    fireEvent.click(await screen.findByRole('button', { name: 'Run tests on v1' }));
    await waitFor(() => expect(evals.triggerEvalRunOn).toHaveBeenCalledWith('suite-1', 'flow-1', 1));
    expect(await screen.findByTestId('version-test-result')).toHaveTextContent(
      '1 of 2 passed on v1. View results',
    );
    expect(screen.getByRole('link', { name: 'View results' })).toHaveAttribute('href', '/evals/suite-1');
  });

  it('offers no test run when the flow has no test cases', async () => {
    setup();
    await screen.findByRole('button', { name: /^v2/ });
    expect(screen.queryByRole('button', { name: /Run tests on/ })).toBeNull();
  });

  it('offers no Restore when the caller cannot write the draft', async () => {
    setup();
    await screen.findByRole('button', { name: /^v2/ });
    expect(screen.queryByRole('button', { name: 'Restore to draft' })).toBeNull();
  });
});
