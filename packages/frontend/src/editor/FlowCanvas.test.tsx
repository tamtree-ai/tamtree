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

  it('pipeline always shows the inspector (empty state when nothing selected)', () => {
    renderPanel({ showCrewChat: false, selected: null, selectedId: null });
    expect(screen.getByText(/select a step to configure/i)).toBeInTheDocument();
    expect(screen.queryByText('Test your crew')).not.toBeInTheDocument();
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
