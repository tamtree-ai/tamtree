import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { CanvasNode } from './convert';
import { EditorSidePanel, FlowCanvas, isEditableTarget } from './FlowCanvas';
import type { FlowDefinition } from './types';
import { DEFAULT_NODE_SETTINGS, type NodeInstance, type NodeManifest } from './types';

/* The crew chat bootstraps a conversation over fetch on mount and opens an
 * SSE stream; stub both so the panel mounts in jsdom. */
function stubChatApi() {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/api/conversations') && init?.method === 'POST') {
        return Promise.resolve(
          new Response(JSON.stringify({ id: 'conv-1', flow_id: 'flow-1' }), {
            status: 201,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ items: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  class FakeEventSource {
    addEventListener() {}
    close() {}
  }
  vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
}

const AGENT_MANIFEST: NodeManifest = {
  name: 'tamtree.agent',
  display_name: 'Agent',
  description: 'Lead agent for a crew.',
  category: 'AI',
  kind: 'ai_root',
  inputs: [{ name: 'main', type: 'main', required: false }],
  outputs: [{ name: 'main', type: 'main', required: false }],
  params: [{ name: 'agent_id', label: 'Agent', type: 'agent_reference' }],
};

function agentNode(): CanvasNode {
  const instance: NodeInstance = {
    id: 'agent_1',
    type: 'tamtree.agent',
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: {},
  };
  return {
    id: 'agent_1',
    type: 'tamtree',
    position: { x: 0, y: 0 },
    data: { instance, manifest: AGENT_MANIFEST, runStatus: 'idle' },
  };
}

function renderPanel(props: Partial<Parameters<typeof EditorSidePanel>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <EditorSidePanel
          showCrewChat={false}
          flowId="flow-1"
          selected={null}
          selectedId={null}
          upstreamNames={[]}
          upstreamSteps={[]}
          pinnedData={{}}
          onParamChange={vi.fn()}
          onCredentialChange={vi.fn()}
          {...props}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('EditorSidePanel', () => {
  it('crew with no selection shows the chat panel, not the inspector', () => {
    stubChatApi();
    renderPanel({ showCrewChat: true, selected: null, selectedId: null });

    expect(screen.getByText('Test your crew')).toBeInTheDocument();
    expect(screen.queryByRole('combobox', { name: 'Agent' })).not.toBeInTheDocument();
    expect(screen.queryByText(/select a step to configure/i)).not.toBeInTheDocument();
  });

  it('crew with an Agent node selected shows the inspector and hides the chat', () => {
    stubChatApi();
    renderPanel({
      showCrewChat: true,
      selected: agentNode(),
      selectedId: 'agent_1',
    });

    // The agent_reference picker (label "Agent") is reachable now.
    expect(screen.getByRole('combobox', { name: 'Agent' })).toBeInTheDocument();
    // The chat stays mounted but hidden so its conversation isn't reset.
    const chat = screen.getByText('Test your crew').closest('div.hidden');
    expect(chat).not.toBeNull();
  });

  it('pipeline without the composer shows the inspector empty state', () => {
    renderPanel({ showCrewChat: false, selected: null, selectedId: null });
    expect(screen.getByText(/select a step to configure/i)).toBeInTheDocument();
    expect(screen.queryByText('Test your crew')).not.toBeInTheDocument();
  });

  it('pipeline with the composer replaces that placeholder (§20.3)', () => {
    stubChatApi();
    renderPanel({ showCrewChat: false, showComposer: true, selected: null, selectedId: null });
    expect(screen.getByText('Composer')).toBeInTheDocument();
    expect(screen.queryByText(/select a step to configure/i)).not.toBeInTheDocument();
  });

  it('pipeline keeps the composer mounted-hidden while a node is selected', () => {
    stubChatApi();
    renderPanel({
      showCrewChat: false,
      showComposer: true,
      selected: agentNode(),
      selectedId: 'agent_1',
    });
    // The inspector takes the cell, but the composer stays in the tree so an
    // in-flight turn's EventSource and transcript survive the selection.
    expect(screen.getByRole('combobox', { name: 'Agent' })).toBeInTheDocument();
    expect(screen.getByText('Composer').closest('div.hidden')).not.toBeNull();
  });

  it('holds param edits while a composer turn is in flight', () => {
    stubChatApi();
    const { container } = renderPanel({
      showCrewChat: false,
      showComposer: true,
      selected: agentNode(),
      selectedId: 'agent_1',
      composerBusy: true,
    });
    expect(screen.getByText(/your changes are paused/i)).toBeInTheDocument();
    // `inert` on the body is what actually blocks pointer *and* keyboard reach,
    // including the CodeMirror/contentEditable surfaces `disabled` would miss.
    expect(container.querySelector('[inert]')).not.toBeNull();
    expect(screen.getByRole('combobox', { name: 'Agent' }).closest('[inert]')).not.toBeNull();
  });

  it('crew selection offers no "run from here" affordance', () => {
    stubChatApi();
    renderPanel({
      showCrewChat: true,
      selected: agentNode(),
      selectedId: 'agent_1',
      onRunFrom: vi.fn(),
    });
    expect(screen.queryByText(/run from here/i)).not.toBeInTheDocument();
  });

  it('a selected member shows the member inspector and keeps the chat mounted (Task 2.2)', () => {
    stubChatApi();
    const onMemberInput = vi.fn();
    renderPanel({
      showCrewChat: true,
      selected: null,
      selectedId: 'member:agent_1:0',
      selectedMember: {
        id: 'member:agent_1:0',
        type: 'member',
        position: { x: 0, y: 0 },
        data: {
          member: {
            id: 'member:agent_1:0',
            agentNodeId: 'agent_1',
            index: 0,
            position: { x: 0, y: 0 },
            name: 'Researcher',
            description: 'finds sources',
            toolCount: 2,
            skillCount: 0,
            member: { name: 'Researcher', description: 'finds sources' },
          },
        },
      },
      onMemberInput,
    });

    expect(screen.getByText('Crew member')).toBeInTheDocument();
    const nameField = screen.getByLabelText('Member name') as HTMLInputElement;
    expect(nameField.value).toBe('Researcher');
    fireEvent.change(nameField, { target: { value: 'Analyst' } });
    expect(onMemberInput).toHaveBeenCalledWith({ name: 'Analyst' });

    // Chat is still mounted, just hidden — its conversation isn't reset.
    expect(screen.getByText('Test your crew').closest('div.hidden')).not.toBeNull();
    // The node inspector is pre-empted by the member inspector.
    expect(screen.queryByText(/select a step to configure/i)).not.toBeInTheDocument();
  });
});

describe('isEditableTarget (undo/redo key scoping)', () => {
  it('claims form fields and rich-text surfaces, not the bare canvas', () => {
    const input = document.createElement('input');
    const textarea = document.createElement('textarea');
    const select = document.createElement('select');
    const editable = document.createElement('div');
    editable.setAttribute('contenteditable', 'true');
    const cmChild = document.createElement('span');
    const cm = document.createElement('div');
    cm.className = 'cm-editor';
    cm.appendChild(cmChild);
    const pane = document.createElement('div');

    expect(isEditableTarget(input)).toBe(true);
    expect(isEditableTarget(textarea)).toBe(true);
    expect(isEditableTarget(select)).toBe(true);
    expect(isEditableTarget(editable)).toBe(true);
    expect(isEditableTarget(cmChild)).toBe(true); // inside a CodeMirror
    expect(isEditableTarget(pane)).toBe(false);
    expect(isEditableTarget(null)).toBe(false);
  });

  /* A checkbox holds no text, so it has no undo stack of its own to protect.
     Claiming it made ⌘Z a no-op immediately after a member tools/skills toggle —
     precisely when the user wants it (CW-MC 1.3, caught in a real browser). */
  it('does not claim inputs that hold no text', () => {
    for (const type of ['checkbox', 'radio', 'button', 'range', 'file']) {
      const input = document.createElement('input');
      input.type = type;
      expect(isEditableTarget(input), `input[type=${type}]`).toBe(false);
    }
  });

  it('still claims text-bearing inputs', () => {
    for (const type of ['text', 'search', 'email', 'password', 'number', 'url']) {
      const input = document.createElement('input');
      input.type = type;
      expect(isEditableTarget(input), `input[type=${type}]`).toBe(true);
    }
  });
});

const TRIGGER_MANIFEST: NodeManifest = {
  name: 'tamtree.manual_trigger',
  display_name: 'Manual trigger',
  description: 'Starts the flow.',
  category: 'Core',
  kind: 'trigger',
  inputs: [],
  outputs: [{ name: 'main', type: 'main', required: false }],
  params: [],
};

const SET_MANIFEST: NodeManifest = {
  name: 'tamtree.set',
  display_name: 'Set fields',
  description: 'Sets fields on the data.',
  category: 'Core',
  kind: 'action',
  inputs: [{ name: 'main', type: 'main', required: false }],
  outputs: [{ name: 'main', type: 'main', required: false }],
  params: [],
};

const CANVAS_MANIFESTS = new Map<string, NodeManifest>([
  [TRIGGER_MANIFEST.name, TRIGGER_MANIFEST],
  [SET_MANIFEST.name, SET_MANIFEST],
]);

function triggerOnlyDefinition(): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      {
        id: 'trigger_1',
        type: 'tamtree.manual_trigger',
        type_version: 1,
        params: {},
        position: [0, 0],
        settings: DEFAULT_NODE_SETTINGS,
        credentials: {},
      },
    ],
    connections: [],
    nodes_in_order: ['trigger_1'],
  } as unknown as FlowDefinition;
}

function stubResizeObserver() {
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
}

describe('FlowCanvas undo/redo', () => {
  it('adds a node, then Cmd-Z removes it and Cmd-Shift-Z restores it', async () => {
    stubResizeObserver();
    const drafts: FlowDefinition[] = [];
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FlowCanvas
            flowId="flow-1"
            definition={triggerOnlyDefinition()}
            manifests={CANVAS_MANIFESTS}
            onDefinitionChange={(definition) => drafts.push(definition)}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const undoButton = screen.getByRole('button', { name: 'Undo' });
    const redoButton = screen.getByRole('button', { name: 'Redo' });
    expect(undoButton).toBeDisabled();
    expect(redoButton).toBeDisabled();

    // Add a node from the palette → one undo entry.
    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(undoButton).toBeEnabled());
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));

    // Cmd-Z on the canvas restores the pre-add draft.
    const wrapper = container.querySelector('div.relative.min-w-0') as HTMLElement;
    fireEvent.keyDown(wrapper, { key: 'z', metaKey: true });
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(1));
    expect(undoButton).toBeDisabled();
    expect(redoButton).toBeEnabled();

    // Cmd-Shift-Z redoes it.
    fireEvent.keyDown(wrapper, { key: 'z', metaKey: true, shiftKey: true });
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));
    expect(redoButton).toBeDisabled();
  });

  it('ignores Cmd-Z that originates inside a text field', async () => {
    stubResizeObserver();
    const drafts: FlowDefinition[] = [];
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FlowCanvas
            flowId="flow-1"
            definition={triggerOnlyDefinition()}
            manifests={CANVAS_MANIFESTS}
            onDefinitionChange={(definition) => drafts.push(definition)}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));

    // A Cmd-Z whose target is a text input inside the canvas must not undo —
    // the field owns its own text history.
    const wrapper = container.querySelector('div.relative.min-w-0') as HTMLElement;
    const input = document.createElement('input');
    wrapper.appendChild(input);
    fireEvent.keyDown(input, { key: 'z', metaKey: true });

    // Still two nodes — canvas undo did not fire.
    expect(drafts.at(-1)!.nodes).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'Undo' })).toBeEnabled();
  });
});

describe('the Composer on the pipeline canvas (§20.3)', () => {
  const TURN_ID = 'turn-1';

  class ComposerEventSource {
    static instances: ComposerEventSource[] = [];
    url: string;
    listeners = new Map<string, (event: MessageEvent<string>) => void>();

    constructor(url: string) {
      this.url = url;
      ComposerEventSource.instances.push(this);
    }

    addEventListener(type: string, handler: (event: MessageEvent<string>) => void) {
      this.listeners.set(type, handler);
    }

    close() {}

    emit(type: string, data: unknown) {
      this.listeners.get(type)?.({ data: JSON.stringify(data) } as MessageEvent<string>);
    }
  }

  function stubComposerApi() {
    ComposerEventSource.instances = [];
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes('/composer/message') && init?.method === 'POST') {
          return Promise.resolve(
            new Response(JSON.stringify({ turn_id: TURN_ID }), {
              status: 202,
              headers: { 'Content-Type': 'application/json' },
            }),
          );
        }
        if (url.endsWith('/api/models')) {
          return Promise.resolve(
            new Response(
              JSON.stringify({ items: [{ id: 'p1', name: 'Sonnet', is_default: true }] }),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          );
        }
        return Promise.resolve(new Response('{}', { status: 200 }));
      }),
    );
    vi.stubGlobal('EventSource', ComposerEventSource as unknown as typeof EventSource);
  }

  /** What the worker hands back: the trigger plus a Set step it composed. */
  function composedDefinition(): FlowDefinition {
    return {
      api_version: 'tamtree.dev/v1',
      flow_type: 'pipeline',
      nodes: [
        {
          id: 'trigger_1',
          type: 'tamtree.manual_trigger',
          type_version: 1,
          params: {},
          position: [0, 0],
          settings: DEFAULT_NODE_SETTINGS,
          credentials: {},
        },
        {
          id: 'set_1',
          type: 'tamtree.set',
          type_version: 1,
          params: {},
          position: [260, 0],
          settings: DEFAULT_NODE_SETTINGS,
          credentials: {},
        },
      ],
      connections: [
        { from_node: 'trigger_1', from_port: 'main', to_node: 'set_1', to_port: 'main' },
      ],
      nodes_in_order: ['trigger_1', 'set_1'],
    } as unknown as FlowDefinition;
  }

  function mountCanvas(drafts: FlowDefinition[]) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FlowCanvas
            flowId="flow-1"
            definition={triggerOnlyDefinition()}
            manifests={CANVAS_MANIFESTS}
            onDefinitionChange={(definition) => drafts.push(definition)}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );
  }

  async function startTurn() {
    const input = await screen.findByPlaceholderText('Describe a change…');
    fireEvent.change(input, { target: { value: 'add a Set step' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(ComposerEventSource.instances.length).toBeGreaterThan(0));
    return ComposerEventSource.instances[0];
  }

  it('applies a turn as ONE undo step — ⌘Z restores the pre-turn canvas', async () => {
    stubResizeObserver();
    stubComposerApi();
    const drafts: FlowDefinition[] = [];
    const { container } = mountCanvas(drafts);

    const undoButton = screen.getByRole('button', { name: 'Undo' });
    expect(undoButton).toBeDisabled();

    const stream = await startTurn();
    // Two edits stream in as chips; neither touches the canvas.
    stream.emit('flow_edit', {
      event: 'flow_edit',
      op: 'add_node',
      node_id: 'set_1',
      summary: 'Added "Set fields" as set_1',
      detail: {},
      revision: 1,
    });
    stream.emit('flow_edit', {
      event: 'flow_edit',
      op: 'add_connection',
      node_id: null,
      summary: 'Connected trigger_1 → set_1',
      detail: {},
      revision: 2,
    });
    expect(drafts.every((definition) => definition.nodes.length === 1)).toBe(true);

    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'applied',
      definition: composedDefinition(),
      open_items: [],
      revision: 2,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });

    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));
    await waitFor(() => expect(undoButton).toBeEnabled());

    // One ⌘Z — not two, even though the agent made two edits.
    const wrapper = container.querySelector('div.relative.min-w-0') as HTMLElement;
    fireEvent.keyDown(wrapper, { key: 'z', metaKey: true });
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(1));
    expect(undoButton).toBeDisabled();
  });

  it('freezes canvas editing while a turn is in flight, and thaws after it', async () => {
    stubResizeObserver();
    stubComposerApi();
    const drafts: FlowDefinition[] = [];
    mountCanvas(drafts);

    const stream = await startTurn();
    await screen.findByText('Composer is editing');

    // The palette is inert: clicking a node type adds nothing to the draft.
    const before = drafts.length;
    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(screen.getByText('Composer is editing')).toBeInTheDocument());
    expect(drafts.length).toBe(before);
    expect(drafts.at(-1)!.nodes).toHaveLength(1);

    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'no_changes',
      definition: null,
      open_items: [],
      revision: 0,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await waitFor(() => expect(screen.queryByText('Composer is editing')).toBeNull());

    // Thawed: the same palette click now lands.
    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));
  });

  it('freezes undo too — a ⌘Z mid-turn would be overwritten by the apply', async () => {
    stubResizeObserver();
    stubComposerApi();
    const drafts: FlowDefinition[] = [];
    const { container } = mountCanvas(drafts);

    // Give the user something to undo: one palette add is one history entry.
    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));
    const undoButton = screen.getByRole('button', { name: 'Undo' });
    await waitFor(() => expect(undoButton).toBeEnabled());

    const stream = await startTurn();
    await screen.findByText('Composer is editing');
    expect(undoButton).toBeDisabled();

    const wrapper = container.querySelector('div.relative.min-w-0') as HTMLElement;
    fireEvent.keyDown(wrapper, { key: 'z', metaKey: true });
    await waitFor(() => expect(screen.getByText('Composer is editing')).toBeInTheDocument());
    expect(drafts.at(-1)!.nodes).toHaveLength(2);

    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'no_changes',
      definition: null,
      open_items: [],
      revision: 0,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await waitFor(() => expect(screen.queryByText('Composer is editing')).toBeNull());

    // Thawed: the same ⌘Z now lands.
    fireEvent.keyDown(wrapper, { key: 'z', metaKey: true });
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(1));
  });

  it('the canvas overlay Stop ends the turn and applies nothing', async () => {
    stubResizeObserver();
    stubComposerApi();
    const drafts: FlowDefinition[] = [];
    mountCanvas(drafts);

    const stream = await startTurn();
    await screen.findByText('Composer is editing');

    // The overlay's Stop — the one the user reaches for while watching the graph.
    const stops = screen.getAllByRole('button', { name: /Stop/ });
    fireEvent.click(stops[0]);

    await waitFor(() => expect(screen.queryByText('Composer is editing')).toBeNull());
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'applied',
      definition: composedDefinition(),
      open_items: [],
      revision: 2,
    });
    // Nothing applied, and the canvas is editable again.
    expect(drafts.at(-1)!.nodes).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Set fields' }));
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));
  });

  it('an open item naming a step selects it, landing the user on its params', async () => {
    stubResizeObserver();
    stubComposerApi();
    const drafts: FlowDefinition[] = [];
    mountCanvas(drafts);

    const stream = await startTurn();
    stream.emit('composer_done', {
      event: 'composer_done',
      status: 'applied',
      definition: composedDefinition(),
      open_items: ['set_1 needs a value for fields'],
      revision: 1,
    });
    stream.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    await waitFor(() => expect(drafts.at(-1)!.nodes).toHaveLength(2));

    fireEvent.click(await screen.findByRole('button', { name: /set_1 needs a value/ }));

    // Selecting swaps the third column from the Composer to that step's params
    // — the Composer stays mounted-hidden so an in-flight turn survives.
    await waitFor(() =>
      expect(screen.getByText('Composer').closest('div.hidden')).not.toBeNull(),
    );
  });
});

describe('crew members on the canvas (Task 2.2)', () => {
  function crewWithLead(): FlowDefinition {
    return {
      api_version: 'tamtree.dev/v1',
      flow_type: 'crew',
      nodes: [
        {
          id: 'agent_1',
          type: 'tamtree.agent',
          type_version: 1,
          params: { agent_id: 'ag_1', members: [] },
          position: [0, 0],
          settings: DEFAULT_NODE_SETTINGS,
          credentials: {},
        },
      ],
      connections: [],
      nodes_in_order: ['agent_1'],
    } as unknown as FlowDefinition;
  }

  it('palette "Add member" appends a member to the lead and emits the draft', async () => {
    stubResizeObserver();
    stubChatApi();
    const drafts: FlowDefinition[] = [];
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FlowCanvas
            flowId="flow-1"
            definition={crewWithLead()}
            manifests={new Map([[AGENT_MANIFEST.name, AGENT_MANIFEST]])}
            onDefinitionChange={(definition) => drafts.push(definition)}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: /Add member/i }));

    await waitFor(() => {
      const members = drafts.at(-1)!.nodes[0].params.members as { name: string }[];
      expect(members).toHaveLength(1);
      expect(members[0].name).toBe('Member 1');
    });
    // The synthetic member node never leaks into the serialized graph (IC1).
    expect(drafts.at(-1)!.nodes).toHaveLength(1);
  });
});

describe('trigger health on the canvas (P12.2 TR10e)', () => {
  /* React Flow leaves a node `visibility: hidden` until it is measured, and
     jsdom never measures — so canvas nodes are outside the accessibility tree
     here and `getByRole`/`getByLabelText` cannot see them (an accessible name
     computes to "" for a hidden element). The dot is queried off the container
     instead; a real browser renders it normally. */
  const dot = (container: HTMLElement) => container.querySelector('[role="status"]');

  function stubHealth(items: unknown[]) {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.includes('/triggers') ? { items } : { items: [] };
        return Promise.resolve(
          new Response(JSON.stringify(body), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }),
    );
  }

  function health(overrides: Record<string, unknown> = {}) {
    return {
      trigger_id: 't1',
      kind: 'schedule',
      node_id: 'trigger_1',
      enabled: true,
      last_fire_at: new Date().toISOString(),
      last_status: 'ok',
      last_error: null,
      fired_count: 1,
      filtered_count: 0,
      next_fire_at: null,
      last_sample: null,
      ...overrides,
    };
  }

  function renderCanvas() {
    stubResizeObserver();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FlowCanvas
            flowId="flow-1"
            definition={triggerOnlyDefinition()}
            manifests={CANVAS_MANIFESTS}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );
  }

  it('shows no dot when the flow has no registered triggers', async () => {
    stubHealth([]);
    const { container } = renderCanvas();
    await waitFor(() => expect(screen.getByText('trigger_1')).toBeInTheDocument());
    expect(dot(container)).toBeNull();
  });

  it('matches health onto the node it was registered from', async () => {
    stubHealth([health({ last_status: 'error', last_error: 'the endpoint could not be reached' })]);
    const { container } = renderCanvas();

    await waitFor(() => expect(dot(container)).not.toBeNull());
    expect(dot(container)!.getAttribute('aria-label')).toBe('Trigger: Not working');
    expect(dot(container)!.getAttribute('title')).toContain('the endpoint could not be reached');
  });

  it('leaves a node alone when the health belongs to a different node', async () => {
    stubHealth([health({ node_id: 'some_other_node' })]);
    const { container } = renderCanvas();
    await waitFor(() => expect(screen.getByText('trigger_1')).toBeInTheDocument());
    expect(dot(container)).toBeNull();
  });
});
