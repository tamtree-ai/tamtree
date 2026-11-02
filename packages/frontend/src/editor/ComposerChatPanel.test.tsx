import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ComposerChatPanel } from './ComposerChatPanel';
import type { ContextStep } from './composer/context';
import type { FlowDefinition } from './types';

const TURN_ID = 'turn-1';

/** B3: a two-step canvas for the context chips to name. */
const STEPS: ContextStep[] = [
  { id: 'set_1', label: 'Set fields', typeLabel: 'Set' },
  { id: 'code_1', label: 'Parity', typeLabel: 'Code' },
];

function draft(): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [],
    connections: [],
    nodes_in_order: [],
  } as unknown as FlowDefinition;
}

function composed(): FlowDefinition {
  return { ...draft(), nodes_in_order: ['slack_1'] } as unknown as FlowDefinition;
}

/** `/api/models` answers with `profiles`; the composer POST answers 202 unless
 *  `messageStatus` says otherwise (the panel's error paths are code-driven). */
function stubApi(
  profiles: unknown[] = [{ id: 'p1', name: 'Sonnet', is_default: true, modality: 'chat' }],
  messageStatus: { status: number; code?: string } = { status: 202 },
) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/composer/message') && init?.method === 'POST') {
      if (messageStatus.status !== 202) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ error: { code: messageStatus.code, message: 'nope' } }),
            { status: messageStatus.status, headers: { 'Content-Type': 'application/json' } },
          ),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ turn_id: TURN_ID }), {
          status: 202,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.endsWith('/api/models')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: profiles }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    /* The Composer collection, headed by the first profile — the panel names
       what it resolves to, so the picker's blank option is not a mystery. */
    if (url.endsWith('/api/model-collections')) {
      const head = profiles[0] as { id: string; name: string } | undefined;
      return Promise.resolve(
        new Response(
          JSON.stringify({
            items: [
              {
                id: 'c-composer',
                slug: 'composer',
                name: 'Composer',
                description: '',
                builtin: 'composer',
                modality: 'chat',
                members: head
                  ? [
                      {
                        profile_id: head.id,
                        name: head.name,
                        provider: 'anthropic',
                        model: 'claude-sonnet-5',
                        modality: 'chat',
                        position: 0,
                      },
                    ]
                  : [],
                used_by_agents: 0,
                created_at: '',
                updated_at: '',
              },
            ],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }
    return Promise.resolve(new Response('{}', { status: 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  static closed = 0;
  url: string;
  listeners = new Map<string, (event: MessageEvent<string>) => void>();

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, handler: (event: MessageEvent<string>) => void) {
    this.listeners.set(type, handler);
  }

  close() {
    FakeEventSource.closed += 1;
  }

  emit(type: string, data: unknown) {
    this.listeners.get(type)?.({ data: JSON.stringify(data) } as MessageEvent<string>);
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
  FakeEventSource.closed = 0;
});

interface MountOptions {
  onApplyEdit?: (definition: FlowDefinition) => void;
  onTurnActive?: (active: boolean, stop?: () => void) => void;
  onSelectNode?: (nodeId: string) => void;
  selectedId?: string | null;
  onUndo?: () => void;
  canUndo?: boolean;
  // B1/B2. Absent by default, which is deliberate: a caller that wires none of
  // them keeps the pre-B1 auto-apply, and the tests above go on testing it.
  onPropose?: (definition: FlowDefinition) => void;
  onApplyProposal?: (definition: FlowDefinition) => void;
  onDiscardProposal?: () => void;
  onHighlightNodes?: (nodeIds: readonly string[] | null) => void;
  onGoToNodes?: (nodeIds: readonly string[], ghost: boolean) => void;
  /** B3. Absent by default: the chip row needs a canvas to name steps from,
   *  and most tests here have none. */
  steps?: ContextStep[];
}

function mount(options: MountOptions = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ComposerChatPanel
          flowId="flow-1"
          flowType="pipeline"
          getDraft={draft}
          selectedId={options.selectedId ?? null}
          steps={options.steps}
          onApplyEdit={options.onApplyEdit ?? (() => {})}
          onTurnActive={options.onTurnActive}
          onSelectNode={options.onSelectNode}
          onUndo={options.onUndo}
          canUndo={options.canUndo}
          onPropose={options.onPropose}
          onApplyProposal={options.onApplyProposal}
          onDiscardProposal={options.onDiscardProposal}
          onHighlightNodes={options.onHighlightNodes}
          onGoToNodes={options.onGoToNodes}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function send(text = 'add a slack step') {
  const input = await screen.findByPlaceholderText('Describe a change…');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(screen.getByRole('button', { name: 'Send' }));
  await waitFor(() => expect(FakeEventSource.instances.length).toBeGreaterThan(0));
  return FakeEventSource.instances[0];
}

const CHIP = {
  event: 'flow_edit',
  op: 'add_node',
  node_id: 'slack_1',
  summary: 'Added "Slack" as slack_1',
  detail: {},
  revision: 1,
} as const;

function doneEvent(definition: FlowDefinition | null = composed(), openItems: string[] = []) {
  return {
    event: 'composer_done',
    status: definition ? 'applied' : 'failed',
    definition,
    open_items: openItems,
    revision: 1,
  };
}

/** A composed definition that really adds a step — `composed()` deliberately
 *  does not (it only moves `nodes_in_order`), which is what makes it the
 *  fixture for B1's "nothing to decide" path. */
function composedWithNode(): FlowDefinition {
  return {
    ...draft(),
    nodes: [
      {
        id: 'slack_1',
        type: 'tamtree.slack_post_message',
        type_version: 1,
        params: { name: 'Post to Slack' },
        position: [0, 0],
        settings: { retries: 0, retry_backoff_s: 1, timeout_s: 60, continue_on_error: false },
        credentials: {},
      },
    ],
    nodes_in_order: ['slack_1'],
  } as unknown as FlowDefinition;
}

/** LA7: a crew lead with one member — the shape a turn proposes when it asks
 *  for a new agent (`new_agent`), and the one Apply returns (`agent_id`). */
function composedWithMember(member: Record<string, unknown>): FlowDefinition {
  const base = composedWithNode();
  return {
    ...base,
    flow_type: 'crew',
    nodes: [
      { ...base.nodes[0], id: 'agent_1', type: 'tamtree.agent', params: { members: [member] } },
    ],
    nodes_in_order: ['agent_1'],
  } as unknown as FlowDefinition;
}

async function landTurn(definition: FlowDefinition = composedWithNode()) {
  const stream = await send();
  stream.emit('flow_edit', CHIP);
  stream.emit('composer_done', { ...doneEvent(definition) });
  // The terminal event is what ends the turn and re-enables the input — a
  // proposal that supersedes another has to be sendable.
  stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
  return stream;
}

describe('ComposerChatPanel — B1 propose before apply', () => {
  it('offers the turn as a proposal and leaves the document alone', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onPropose = vi.fn();
    const onApplyEdit = vi.fn();
    mount({ onPropose, onApplyEdit });

    await landTurn();

    await screen.findByTestId('composer-proposal');
    expect(onPropose).toHaveBeenCalledTimes(1);
    expect(onPropose.mock.calls[0][0]).toEqual(composedWithNode());
    // The old path is not also taken — that would be applying it twice over.
    expect(onApplyEdit).not.toHaveBeenCalled();
    expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'pending');
    expect(screen.getByText('Add Post to Slack')).toBeInTheDocument();
    // The turn's own narration is in the future tense, and the streamed chip
    // it duplicates is gone.
    expect(screen.getByText('Here is the 1 change I would make.')).toBeInTheDocument();
    expect(screen.queryByText('Added "Slack" as slack_1')).toBeNull();
  });

  it('applies straight through when there is nothing to decide', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onPropose = vi.fn();
    const onApplyEdit = vi.fn();
    mount({ onPropose, onApplyEdit });

    // `composed()` re-orders and nothing else: no rows, so no question.
    await landTurn(composed());

    await waitFor(() => expect(onApplyEdit).toHaveBeenCalledTimes(1));
    expect(onPropose).not.toHaveBeenCalled();
    expect(screen.queryByTestId('composer-proposal')).toBeNull();
  });

  it('Apply hands the definition back; Discard hands nothing back but keeps the card', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyProposal = vi.fn();
    const onDiscardProposal = vi.fn();
    mount({ onPropose: vi.fn(), onApplyProposal, onDiscardProposal });

    await landTurn();
    fireEvent.click(await screen.findByRole('button', { name: 'Discard' }));

    expect(onDiscardProposal).toHaveBeenCalledTimes(1);
    expect(onApplyProposal).not.toHaveBeenCalled();
    expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'discarded');

    // The definition survives the discard — that is what makes the offer real.
    fireEvent.click(screen.getByRole('button', { name: 'Apply after all' }));
    expect(onApplyProposal).toHaveBeenCalledWith(composedWithNode());
    await waitFor(() =>
      expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'applied'),
    );
  });

  it('LA7: Apply creates the agents a turn asked for, then applies their ids', async () => {
    const fetchMock = stubApi();
    const base = fetchMock.getMockImplementation()!;
    const applied = composedWithMember({ name: 'Researcher', agent_id: 'ag-new' });
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) =>
      String(input).endsWith('/composer/agents')
        ? Promise.resolve(
            new Response(JSON.stringify({ definition: applied, agent_ids: ['ag-new'] }), {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }),
          )
        : base(input, init),
    );
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyProposal = vi.fn();
    mount({ onPropose: vi.fn(), onApplyProposal });
    const proposed = composedWithMember({ name: 'Researcher', new_agent: { instructions: 'Find.' } });

    await landTurn(proposed);
    // Nothing is created while the user is still deciding.
    await screen.findByTestId('composer-proposal');
    const agentsCalls = () =>
      fetchMock.mock.calls.filter(([input]) => String(input).endsWith('/composer/agents'));
    expect(agentsCalls()).toHaveLength(0);

    fireEvent.click(screen.getByRole('button', { name: 'Apply to canvas' }));

    await waitFor(() => expect(onApplyProposal).toHaveBeenCalledWith(applied));
    expect(agentsCalls()).toHaveLength(1);
    expect(JSON.parse(String(agentsCalls()[0][1]?.body))).toEqual({ definition: proposed });
    expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'applied');
  });

  it('LA7: a failed agent create applies nothing and leaves the proposal open', async () => {
    const fetchMock = stubApi();
    const base = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) =>
      String(input).endsWith('/composer/agents')
        ? Promise.resolve(
            new Response(
              JSON.stringify({ error: { code: 'internal', message: 'Could not create agents.' } }),
              { status: 500, headers: { 'Content-Type': 'application/json' } },
            ),
          )
        : base(input, init),
    );
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyProposal = vi.fn();
    mount({ onPropose: vi.fn(), onApplyProposal });

    await landTurn(composedWithMember({ name: 'Researcher', new_agent: { instructions: 'Find.' } }));
    fireEvent.click(await screen.findByRole('button', { name: 'Apply to canvas' }));

    await screen.findByText('Could not create agents.');
    expect(onApplyProposal).not.toHaveBeenCalled();
    expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'pending');
  });

  it('a new turn supersedes an undecided proposal', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onDiscardProposal = vi.fn();
    mount({ onPropose: vi.fn(), onDiscardProposal });

    await landTurn();
    await screen.findByTestId('composer-proposal');

    await send('actually, use email');
    // The ghosts come down, and the card says what became of it rather than
    // sitting there still asking.
    expect(onDiscardProposal).toHaveBeenCalledTimes(1);
    await waitFor(() =>
      expect(screen.getByTestId('composer-proposal')).toHaveAttribute('data-status', 'discarded'),
    );
  });

  it('B2: a change row reports what it is about, on hover and on click', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onHighlightNodes = vi.fn();
    const onGoToNodes = vi.fn();
    mount({ onPropose: vi.fn(), onHighlightNodes, onGoToNodes });

    await landTurn();
    const row = await screen.findByTestId('change-row');

    fireEvent.mouseEnter(row);
    expect(onHighlightNodes).toHaveBeenLastCalledWith(['slack_1']);
    fireEvent.mouseLeave(row);
    expect(onHighlightNodes).toHaveBeenLastCalledWith(null);

    // A step the document has never heard of: the canvas is told so, because
    // only it can decide that framing a ghost is the most it can do.
    fireEvent.click(row);
    expect(onGoToNodes).toHaveBeenCalledWith(['slack_1'], true);
  });
});

describe('B4 — grouped starters', () => {
  it('groups the opening screen and reads it off the graph', async () => {
    stubApi();

    // `draft()` has no nodes at all, so this is a flow nobody has started.
    mount();

    expect(await screen.findByText('Start something')).toBeInTheDocument();
    expect(screen.queryByText('Change this flow')).not.toBeInTheDocument();
  });

  it('leaves an explanation turn as its own answer', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const stream = await send('what does this flow do?');
    stream.emit('token', { event: 'token', delta: 'It fetches a feed and posts to Slack.' });
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'no_changes',
      definition: null,
      open_items: [],
      revision: 0,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    expect(
      await screen.findByText('It fetches a feed and posts to Slack.'),
    ).toBeInTheDocument();
    // Explaining is not editing. "I did not change anything." under a good
    // answer reads as a failure report on a turn that did what was asked.
    expect(screen.queryByText('I did not change anything.')).not.toBeInTheDocument();
  });

  it('still says so when a silent turn changes nothing', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const stream = await send();
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'no_changes',
      definition: null,
      open_items: [],
      revision: 0,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    expect(await screen.findByText('I did not change anything.')).toBeInTheDocument();
  });
});

describe('B3 — context chips', () => {
  async function chipRow() {
    // The row lives beside the input, so the model list has to have answered.
    await screen.findByPlaceholderText('Describe a change…');
    return screen.getByTestId('composer-context');
  }

  it('says Whole flow when nothing is selected', async () => {
    stubApi();

    mount({ steps: STEPS });

    expect(await chipRow()).toHaveTextContent('Whole flow');
  });

  it('names the selected step, and posts it as context', async () => {
    const fetchMock = stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount({ selectedId: 'code_1', steps: STEPS });
    expect(await chipRow()).toHaveTextContent('Parity');

    await send();
    const post = fetchMock.mock.calls.find(
      ([url, init]) =>
        String(url).includes('/composer/message') && (init as RequestInit)?.method === 'POST',
    );
    const body = JSON.parse(String((post![1] as RequestInit).body)) as Record<string, unknown>;
    expect(body.context_node_ids).toEqual(['code_1']);
  });

  it('takes the selection off the turn when its chip is removed', async () => {
    const fetchMock = stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount({ selectedId: 'code_1', steps: STEPS });
    fireEvent.click(
      await screen.findByRole('button', { name: 'Remove Parity from context' }),
    );
    expect(await chipRow()).toHaveTextContent('Whole flow');

    await send();
    const post = fetchMock.mock.calls.find(
      ([url, init]) =>
        String(url).includes('/composer/message') && (init as RequestInit)?.method === 'POST',
    );
    const body = JSON.parse(String((post![1] as RequestInit).body)) as Record<string, unknown>;
    // The whole point: the step is still selected on the canvas and no longer
    // steering the turn.
    expect(body.context_node_ids).toEqual([]);
  });

  it('adds a step from the picker, on top of the selected one', async () => {
    stubApi();

    mount({ selectedId: 'code_1', steps: STEPS });
    fireEvent.click(await screen.findByRole('button', { name: /Add context/ }));
    fireEvent.click(await screen.findByRole('option', { name: /Set fields/ }));

    const row = await chipRow();
    expect(row).toHaveTextContent('Set fields');
    expect(row).toHaveTextContent('Parity');
  });

  it('is not drawn at all on an empty canvas', async () => {
    stubApi();

    mount({ steps: [] });

    await screen.findByPlaceholderText('Describe a change…');
    expect(screen.queryByTestId('composer-context')).not.toBeInTheDocument();
  });
});

describe('ComposerChatPanel', () => {
  it('posts the draft, the context and no pinned profile, then tails the turn', async () => {
    const fetchMock = stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount({ selectedId: 'set_1', steps: STEPS });
    const stream = await send('add a slack step');

    const post = fetchMock.mock.calls.find(([url, init]) =>
      String(url).includes('/composer/message') && (init as RequestInit)?.method === 'POST',
    );
    const body = JSON.parse(String((post![1] as RequestInit).body)) as Record<string, unknown>;
    expect(body).toMatchObject({
      content: 'add a slack step',
      // B3: the selection reaches the worker as a context chip, which is the
      // one the user can see and take off.
      context_node_ids: ['set_1'],
      /* Null, not the first profile in the list. That is what makes the server
         consult the Composer collection (`_resolve_profile_name`) — the
         workspace's stated answer to "which model composes". The panel used to
         pin `items[0]` before a turn had run, so that collection could be
         ordered on its own page and never once be reached from here. */
      model_profile_id: null,
      messages: [],
    });
    expect(body.definition).toEqual(draft());
    expect(stream.url).toBe(`/api/flows/flow-1/composer/turns/${TURN_ID}/stream`);
  });

  it('renders edit chips as they stream and applies the definition exactly once', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyEdit = vi.fn();

    mount({ onApplyEdit });
    const stream = await send();

    stream.emit('flow_edit', CHIP);
    expect(await screen.findByText('Added "Slack" as slack_1')).toBeInTheDocument();
    expect(onApplyEdit).not.toHaveBeenCalled(); // nothing lands before composer_done

    stream.emit('composer_done', doneEvent(composed(), ['pick a channel on slack_1']));
    await waitFor(() => expect(onApplyEdit).toHaveBeenCalledTimes(1));
    expect(onApplyEdit).toHaveBeenCalledWith(composed());

    // A duplicated frame (an at-least-once redelivery, or a replayed reconnect)
    // must not apply the definition a second time — that would be a second undo
    // entry for one turn.
    stream.emit('composer_done', doneEvent(composed(), ['pick a channel on slack_1']));
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await waitFor(() =>
      expect(screen.getByText(/pick a channel on slack_1/)).toBeInTheDocument(),
    );
    expect(onApplyEdit).toHaveBeenCalledTimes(1);
  });

  it('groups the streamed chips into one build card with an Undo wired to the canvas history', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onUndo = vi.fn();

    mount({ onUndo, canUndo: true });
    const stream = await send();

    const secondChip = { ...CHIP, node_id: 'slack_2', summary: 'Wired slack_1 to slack_2' };
    stream.emit('flow_edit', CHIP);
    stream.emit('flow_edit', secondChip);
    expect(await screen.findByText('Added "Slack" as slack_1')).toBeInTheDocument();
    expect(screen.getByText('Wired slack_1 to slack_2')).toBeInTheDocument();
    // Not applied yet, so no footer and no Undo.
    expect(screen.queryByRole('button', { name: 'Undo' })).toBeNull();

    stream.emit('composer_done', doneEvent(composed(), []));
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    const undoButton = await screen.findByRole('button', { name: 'Undo' });
    fireEvent.click(undoButton);
    expect(onUndo).toHaveBeenCalledTimes(1);
  });

  it('offers no Undo on the build card once the canvas history has moved past it', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount({ onUndo: vi.fn(), canUndo: false });
    const stream = await send();
    stream.emit('flow_edit', CHIP);
    stream.emit('composer_done', doneEvent(composed(), []));
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    await screen.findByText('Added "Slack" as slack_1');
    expect(screen.queryByRole('button', { name: 'Undo' })).toBeNull();
  });

  it('starting a new chat clears the transcript', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const stream = await send();
    stream.emit('composer_done', doneEvent());
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await screen.findByText('Made 1 change to your flow.');

    fireEvent.click(await screen.findByRole('button', { name: 'New conversation' }));

    expect(screen.queryByText('Made 1 change to your flow.')).toBeNull();
    expect(await screen.findByText('Describe the flow you want.')).toBeInTheDocument();
  });

  it('raises and clears the soft-freeze signal around a turn', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onTurnActive = vi.fn();

    mount({ onTurnActive });
    const stream = await send();

    await waitFor(() => expect(onTurnActive).toHaveBeenCalledWith(true, expect.any(Function)));
    stream.emit('composer_done', doneEvent());
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await waitFor(() => expect(onTurnActive).toHaveBeenLastCalledWith(false));
  });

  it('Stop closes the stream and leaves the canvas untouched', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyEdit = vi.fn();

    mount({ onApplyEdit });
    const stream = await send();
    stream.emit('flow_edit', CHIP);

    fireEvent.click(await screen.findByRole('button', { name: /Stop/ }));

    await waitFor(() => expect(FakeEventSource.closed).toBeGreaterThan(0));
    expect(onApplyEdit).not.toHaveBeenCalled();
    // The input comes back, so the user can carry on immediately.
    expect(await screen.findByPlaceholderText('Describe a change…')).toBeEnabled();
  });

  it('a result arriving after Stop is discarded, not applied', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyEdit = vi.fn();

    mount({ onApplyEdit });
    const stream = await send();
    fireEvent.click(await screen.findByRole('button', { name: /Stop/ }));

    // The real EventSource is closed by then; this is the belt-and-braces case
    // of a frame already in flight when the user hit Stop.
    stream.emit('composer_done', doneEvent());
    await waitFor(() => expect(screen.queryByRole('button', { name: /Stop/ })).toBeNull());
    expect(onApplyEdit).not.toHaveBeenCalled();
  });

  it('gives up on a turn that never streams anything, rather than spinning forever', async () => {
    // The turn nobody polls for: `ComposerWorkflow` starts on
    // tamtree-system/tq-crew, and with no worker there it sits in
    // `WorkflowTaskScheduled`. No workflow code runs, so `fail_composer_turn`
    // never publishes the terminal event that would close the stream — the
    // panel is the only thing left that can notice.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stubApi();
      vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
      const onTurnActive = vi.fn();

      mount({ onTurnActive });
      await send();
      expect(await screen.findByRole('button', { name: /Stop/ })).toBeInTheDocument();

      await vi.advanceTimersByTimeAsync(120_000);

      expect(
        await screen.findByText('The Composer is unavailable right now. Try again in a moment.'),
      ).toBeInTheDocument();
      // The freeze lifts and the input comes back — the canvas is usable again.
      await waitFor(() => expect(onTurnActive).toHaveBeenLastCalledWith(false));
      expect(await screen.findByPlaceholderText('Describe a change…')).toBeEnabled();
    } finally {
      vi.useRealTimers();
    }
  });

  it('does not give up on a turn that is streaming, however long it runs', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      stubApi();
      vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

      mount();
      const stream = await send();
      // One event is proof a worker has it; the model may then think for a
      // long time on a single edit, which is the activity heartbeat's problem.
      stream.emit('flow_edit', CHIP);

      await vi.advanceTimersByTimeAsync(300_000);

      expect(await screen.findByRole('button', { name: /Stop/ })).toBeInTheDocument();
      expect(
        screen.queryByText('The Composer is unavailable right now. Try again in a moment.'),
      ).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('offers the Add-a-model CTA and disables the input when there are no profiles', async () => {
    stubApi([]);
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();

    expect(await screen.findByText('No models yet.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Add a model/ })).toHaveAttribute('href', '/models');
    expect(
      screen.getByPlaceholderText('Add a model profile to use the Composer'),
    ).toBeDisabled();
  });

  it('starts on the Composer collection and sends the profile the user picks instead', async () => {
    const fetchMock = stubApi([
      { id: 'p1', name: 'Sonnet', is_default: true, modality: 'chat' },
      { id: 'p2', name: 'Haiku', is_default: false, modality: 'chat' },
    ]);
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const select = (await screen.findByLabelText('Model')) as HTMLSelectElement;
    // Empty = "no pinned profile", which is the collection's turn to answer.
    expect(select.value).toBe('');

    fireEvent.change(select, { target: { value: 'p2' } });
    await send();

    const post = fetchMock.mock.calls.find(([url]) => String(url).includes('/composer/message'));
    const body = JSON.parse(String((post![1] as RequestInit).body)) as Record<string, unknown>;
    expect(body.model_profile_id).toBe('p2');
  });

  /* The collection is named on the control, with the model it currently
     resolves to, so "which model composes" is answerable without leaving the
     panel — and visibly changes when someone reorders that collection. */
  it('names the model the Composer collection currently resolves to', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    await screen.findByLabelText('Model');
    expect(await screen.findByText('Composer collection · Sonnet')).toBeInTheDocument();
  });

  it('names the budget gate rather than failing generically (402)', async () => {
    stubApi([{ id: 'p1', name: 'Sonnet', is_default: true, modality: 'chat' }], {
      status: 402,
      code: 'budget_exceeded',
    });
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const input = await screen.findByPlaceholderText('Describe a change…');
    fireEvent.change(input, { target: { value: 'add a slack step' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));

    expect(await screen.findByText(/Monthly budget reached/)).toBeInTheDocument();
    // No turn started, so the canvas never froze.
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it('reports a failed turn with the server message and reopens the input', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onApplyEdit = vi.fn();

    mount({ onApplyEdit });
    const stream = await send();

    stream.emit('composer_done', doneEvent(null));
    stream.emit('run_failed', {
      event: 'run_failed',
      error_code: 'composer_failed',
      message: 'The composer could not finish this turn.',
    });

    expect(
      await screen.findByText('The composer could not finish this turn.'),
    ).toBeInTheDocument();
    expect(onApplyEdit).not.toHaveBeenCalled();
    expect(await screen.findByPlaceholderText('Describe a change…')).toBeEnabled();
  });

  it('carries the prior turns back as transcript context', async () => {
    const fetchMock = stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const stream = await send('add a slack step');
    stream.emit('composer_done', doneEvent());
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    const input = await screen.findByPlaceholderText('Describe a change…');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, { target: { value: 'now add error handling' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));

    // Let the second turn's stream open before the test ends — otherwise the
    // effect commits after `unstubAllGlobals` and blows up on a real
    // `EventSource` that jsdom does not provide.
    await waitFor(() => expect(FakeEventSource.instances).toHaveLength(2));

    const posts = fetchMock.mock.calls.filter(([url]) =>
      String(url).includes('/composer/message'),
    );
    expect(posts).toHaveLength(2);
    const body = JSON.parse(String((posts[1][1] as RequestInit).body)) as {
      messages: { role: string; content: string }[];
    };
    // The user's first message and the synthesized assistant summary — the edit
    // chips are UI and never travel back.
    expect(body.messages.map((turn) => turn.role)).toEqual(['user', 'assistant']);
    expect(body.messages[0].content).toBe('add a slack step');
  });

  it('turns an open item that names a step into a link to that step', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onSelectNode = vi.fn();

    mount({ onSelectNode });
    const stream = await send();

    const withNode = {
      ...composed(),
      nodes: [{ id: 'slack_1', type: 'tamtree-nodes.slack', params: {}, position: [0, 0] }],
    } as unknown as FlowDefinition;
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'applied',
      definition: withNode,
      open_items: [
        'slack_1 needs a slack_api credential',
        'this crew has no lead agent yet',
      ],
      revision: 1,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    const item = await screen.findByRole('button', {
      name: 'slack_1 needs a slack_api credential',
    });
    fireEvent.click(item);
    expect(onSelectNode).toHaveBeenCalledWith('slack_1');

    // An item that names no step leads nowhere, so it is not a button —
    // nothing should look clickable that cannot be clicked.
    expect(screen.getByText('this crew has no lead agent yet').tagName).not.toBe('BUTTON');
  });

  it('a dry-run failure names the step it happened on', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onSelectNode = vi.fn();

    mount({ onSelectNode });
    const stream = await send();

    const withNode = {
      ...composed(),
      nodes: [{ id: 'code_1', type: 'tamtree.code', params: {}, position: [0, 0] }],
    } as unknown as FlowDefinition;
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'applied',
      definition: withNode,
      open_items: ['code_1 failed a test run: TypeError: not a list'],
      revision: 1,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    fireEvent.click(await screen.findByRole('button', { name: /code_1 failed a test run/ }));
    expect(onSelectNode).toHaveBeenCalledWith('code_1');
  });

  it('renders a guardrail warning with the badge every other panel uses', async () => {
    stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const stream = await send();

    stream.emit('guardrail', {
      event: 'guardrail',
      rule: 'code_safety.destructive_fs',
      action: 'warn',
      detail: 'code_1 deletes a directory tree (`shutil.rmtree`) — review before running',
      iteration: 1,
    });

    expect(await screen.findByText(/shutil.rmtree/)).toBeInTheDocument();
  });

  it('loads an example prompt into the input without sending it', async () => {
    const fetchMock = stubApi();
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);

    mount();
    const example = await screen.findByText(/Build a flow that fetches an RSS feed/);
    fireEvent.click(example);

    const input = (await screen.findByPlaceholderText(
      'Describe a change…',
    )) as HTMLInputElement;
    await waitFor(() => expect(input.value).toMatch(/RSS feed/));
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes('/composer/message')),
    ).toBe(false);
  });
});
