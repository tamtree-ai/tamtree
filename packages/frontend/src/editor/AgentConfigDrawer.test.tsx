import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AGENT_SECTION_ANCHORS } from '../components/attachments/agent-anchors';
import type { Agent } from '../lib/agents';
import { AgentConfigDrawer } from './AgentConfigDrawer';
import { AgentReadthrough } from './AgentReadthrough';

/* The drawer reaches a facet by scrolling its **own** body, never by
   `scrollIntoView` — that default walks up and scrolls every scrollable
   ancestor, including the `overflow-hidden` editor grid, which is what used to
   slide the whole editor sideways. jsdom has no layout, so `scrollTop` lands on
   0 whatever we do; spying the helper is the only way left to assert *which*
   element the drawer aimed at. */
const scrollWithin = vi.hoisted(() => vi.fn());
vi.mock('./inspector-focus', async (importActual) => ({
  ...(await importActual<typeof import('./inspector-focus')>()),
  scrollWithin,
}));

/** A D-AI4 attachment summary — what the server sends back beside `tool_ids`,
 *  and where the read-through strip's approval count comes from. */
function toolSummary(id: string, name: string, sideEffecting: boolean) {
  return {
    id,
    name,
    description: '',
    side_effecting: sideEffecting,
    review_status: 'approved',
    mcp_server_id: null,
    mcp_server_name: null,
    kind: 'native',
    allow_autonomous: false,
  };
}

const AGENT: Agent = {
  id: 'agent_1',
  name: 'Support Lead',
  description: null,
  version: 3,
  instructions: 'Be helpful.',
  model_profile_id: null,
  model_profile_name: null,
  persona_id: null,
  persona_name: null,
  policy_ids: [],
  allow_general_subagents: false,
  memory_mode: 'long_term',
  model_tier: null,
  skill_version_ids: [],
  tool_ids: ['t1'],
  knowledge_base_ids: [],
  tools: [toolSummary('t1', 'orders', false)],
  skills: [],
  knowledge: [],
  created_at: '',
  updated_at: '',
};

function json(payload: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

/** The agent GET/PATCH plus the six catalogs; `agent` lets a test change what a
 *  refetch returns, which is how the strip-refresh case proves itself. */
function stubApi(agent: () => Agent = () => AGENT) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'PATCH') return json(agent());
    if (url.endsWith('/api/agents/agent_1')) return json(agent());
    if (url.includes('/api/tools')) {
      // The picker calls this with `q` / `mcp_server_id` / `limit`, so match on
      // the path rather than the whole URL.
      const items = [
        { id: 't1', name: 'orders', side_effecting: false, mcp_server_id: null },
        { id: 't2', name: 'refunds', side_effecting: true, mcp_server_id: null },
      ];
      return json({ items, total: items.length });
    }
    return json({ items: [], total: 0 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** Instructions are a WYSIWYG since task 2.2. Its raw-markdown toggle is the
 *  user-facing way to set the stored string exactly, and the only one a
 *  `fireEvent.change` can drive — a contenteditable has no value setter. Both
 *  editors answer to the same accessible name, so this finds whichever shows. */
const instructionsField = () => screen.getByRole('textbox', { name: 'Instructions' });

async function editInstructions(value: string) {
  fireEvent.click(await screen.findByRole('button', { name: 'Raw markdown' }));
  fireEvent.change(instructionsField(), { target: { value } });
}

describe('AgentConfigDrawer', () => {
  it('renders the agent form with an escape hatch to the full editor', async () => {
    stubApi();
    mount(<AgentConfigDrawer agentId="agent_1" facet="tools" onClose={vi.fn()} />);

    expect(await screen.findByText('Support Lead')).toBeInTheDocument();
    expect(await screen.findByRole('textbox', { name: 'Instructions' })).toHaveTextContent(
      'Be helpful.',
    );
    expect(screen.getByRole('link', { name: 'Open full editor' })).toHaveAttribute(
      'href',
      '/agents/agent_1',
    );
  });

  it('scrolls to the section the clicked tile named', async () => {
    stubApi();
    scrollWithin.mockClear();
    const scrollIntoView = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoView;
    const { container } = mount(
      <AgentConfigDrawer agentId="agent_1" facet="guardrails" onClose={vi.fn()} />,
    );

    await screen.findByRole('textbox', { name: 'Instructions' });
    await waitFor(() => expect(scrollWithin).toHaveBeenCalled());
    // The scrolled element is the Policies section, not some other card — and
    // the thing scrolled is the drawer's own body, not the editor behind it.
    const [body, target] = scrollWithin.mock.calls[0] as [HTMLElement, HTMLElement];
    expect(target).toBe(container.ownerDocument.getElementById('agent-guardrails'));
    expect(body.className).toContain('overflow-y-auto');
    expect(scrollIntoView).not.toHaveBeenCalled();
  });

  it('resolves every AGENT_SECTION_ANCHORS id in the drawer variant (task 5.8)', async () => {
    // No `facet` at all — every section renders regardless of which tile was
    // clicked, so this proves the ids exist in the compact-density DOM, not
    // just that the one requested facet scrolls correctly (the two tests
    // below cover scrolling for `guardrails` and `model`).
    stubApi();
    const { container } = mount(<AgentConfigDrawer agentId="agent_1" onClose={vi.fn()} />);

    await screen.findByRole('textbox', { name: 'Instructions' });
    for (const id of Object.values(AGENT_SECTION_ANCHORS)) {
      expect(container.ownerDocument.getElementById(id)).not.toBeNull();
    }
  });

  it('opens the Advanced-settings disclosure before scrolling to a facet inside it', async () => {
    // A closed `<details>` hides its content from layout, so scrolling to an
    // anchor inside one is a no-op unless the drawer opens it first
    // (`revealAgentAnchor`). `memory` is the example because phase E moved
    // `model` out to a top-level section — see the case below, which is the
    // other half of the same guarantee.
    stubApi();
    scrollWithin.mockClear();
    const { container } = mount(
      <AgentConfigDrawer agentId="agent_1" facet="memory" onClose={vi.fn()} />,
    );

    await screen.findByRole('textbox', { name: 'Instructions' });
    await waitFor(() => expect(scrollWithin).toHaveBeenCalled());
    const anchor = container.ownerDocument.getElementById('agent-memory');
    expect(scrollWithin.mock.calls[0][1]).toBe(anchor);
    expect(anchor?.closest('details')).toHaveAttribute('open');
  });

  /* The deep link the plan called the highest-risk silent breakage in phase E:
     `model` is no longer inside a disclosure, so nothing has to be opened —
     but it still has to be found and scrolled to. */
  it('scrolls to the model facet now that it is a top-level section', async () => {
    stubApi();
    scrollWithin.mockClear();
    const { container } = mount(
      <AgentConfigDrawer agentId="agent_1" facet="model" onClose={vi.fn()} />,
    );

    await screen.findByRole('textbox', { name: 'Instructions' });
    await waitFor(() => expect(scrollWithin).toHaveBeenCalled());
    const anchor = container.ownerDocument.getElementById('agent-model');
    expect(scrollWithin.mock.calls[0][1]).toBe(anchor);
    expect(anchor?.closest('details')).toBeNull();
  });

  it('saves the edited form as a PATCH', async () => {
    const fetchMock = stubApi();
    mount(<AgentConfigDrawer agentId="agent_1" facet="tools" onClose={vi.fn()} />);

    await editInstructions('Be brief.');
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    const patch = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PATCH');
      expect(call).toBeTruthy();
      return call!;
    });
    expect(String(patch[0])).toBe('/api/agents/agent_1');
    expect(JSON.parse(String((patch[1] as RequestInit).body)).instructions).toBe('Be brief.');
  });

  it('closes without a prompt when nothing was edited', async () => {
    stubApi();
    const onClose = vi.fn();
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true);
    mount(<AgentConfigDrawer agentId="agent_1" facet="tools" onClose={onClose} />);

    await screen.findByRole('textbox', { name: 'Instructions' });
    fireEvent.click(screen.getByRole('button', { name: 'Close' })); // the panel's ✕
    expect(confirm).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it('guards a dirty close, and stays open if the user cancels', async () => {
    stubApi();
    const onClose = vi.fn();
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    mount(<AgentConfigDrawer agentId="agent_1" facet="tools" onClose={onClose} />);

    await editInstructions('Be brief.');
    fireEvent.click(screen.getByRole('button', { name: 'Close' })); // the panel's ✕
    expect(confirm).toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();

    confirm.mockReturnValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Close' })); // the panel's ✕
    expect(onClose).toHaveBeenCalled();
  });

  it('refreshes the read-through tiles after a save, via the shared query key', async () => {
    // IM4: the drawer's save invalidates ['agent', id] and the strip fetches on
    // that key, so the tiles re-render with the new count without any wiring
    // between the two components. Asserted rather than assumed.
    let current = AGENT;
    stubApi(() => current);
    mount(
      <>
        <AgentReadthrough agentId="agent_1" />
        <AgentConfigDrawer agentId="agent_1" facet="tools" onClose={vi.fn()} />
      </>,
    );

    expect(await screen.findByRole('link', { name: /Tools: 1 tool/ })).toBeInTheDocument();

    // Attach the second tool through the picker; the refetch reflects it — ids
    // and summaries together, as the server sends them.
    current = {
      ...AGENT,
      tool_ids: ['t1', 't2'],
      tools: [...AGENT.tools, toolSummary('t2', 'refunds', true)],
    };
    fireEvent.click(screen.getByRole('button', { name: /Add tool/ }));
    // By name: the drawer itself is a dialog too.
    const picker = within(screen.getByRole('dialog', { name: 'Add tools' }));
    fireEvent.change(picker.getByLabelText('Search tools'), { target: { value: 'refunds' } });
    fireEvent.click(await picker.findByRole('checkbox', { name: /refunds/ }));
    fireEvent.click(picker.getByRole('button', { name: 'Add 1 tool' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(
      await screen.findByRole('link', { name: /Tools: 2 · approval/ }),
    ).toBeInTheDocument();
  });
});

describe('read-through tile activation', () => {
  it('opens the drawer in place on a plain click, without navigating', async () => {
    stubApi();
    const onOpenFacet = vi.fn();
    mount(<AgentReadthrough agentId="agent_1" onOpenFacet={onOpenFacet} />);

    const tools = await screen.findByRole('link', { name: /Tools: 1 tool/ });
    const event = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 });
    fireEvent(tools, event);

    expect(onOpenFacet).toHaveBeenCalledWith('tools');
    expect(event.defaultPrevented).toBe(true); // no route change
  });

  it('leaves a ⌘-click to the browser, so the tile is still a real link', async () => {
    stubApi();
    const onOpenFacet = vi.fn();
    mount(<AgentReadthrough agentId="agent_1" onOpenFacet={onOpenFacet} />);

    const tools = await screen.findByRole('link', { name: /Tools: 1 tool/ });
    expect(tools).toHaveAttribute('href', '/agents/agent_1#agent-tools');
    fireEvent.click(tools, { metaKey: true });
    expect(onOpenFacet).not.toHaveBeenCalled();
  });
});
