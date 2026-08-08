import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { groupByCategory, NodePalette } from './NodePalette';
import type { FlowDefinition, NodeInstance, NodeManifest } from './types';

function manifest(overrides: Partial<NodeManifest> & { name: string }): NodeManifest {
  return {
    display_name: overrides.name,
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [],
    outputs: [],
    params: [],
    ...overrides,
  };
}

const CATALOG = [
  manifest({ name: 'tamtree.http_request', display_name: 'HTTP Request', category: 'Apps' }),
  manifest({ name: 'tamtree.if', display_name: 'If', category: 'Logic' }),
  manifest({ name: 'tamtree.wait', display_name: 'Wait', category: 'Logic' }),
  manifest({
    name: 'tamtree.manual_trigger',
    display_name: 'Manual Trigger',
    category: 'Core',
    kind: 'trigger',
    description: 'Start the flow by hand',
  }),
];
const MANIFESTS = new Map(CATALOG.map((entry) => [entry.name, entry]));

const PIPELINE_DEF: FlowDefinition = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [],
  connections: [],
  nodes_in_order: [],
};

describe('groupByCategory', () => {
  it('orders categories by CATEGORY_ORDER, then unknown ones alphabetically', () => {
    // 'Logic' is a first-party section so it leads; 'Apps' and 'Core' are not in
    // CATEGORY_ORDER (this fixture predates the taxonomy) so they append after
    // it, alphabetically against each other. Items inside a section stay sorted
    // by display name.
    const groups = groupByCategory(CATALOG);
    expect(groups.map(([category]) => category)).toEqual(['Logic', 'Apps', 'Core']);
    expect(groups[0][1].map((entry) => entry.display_name)).toEqual(['If', 'Wait']);
  });

  it('filters case-insensitively across name, display name, and description', () => {
    expect(groupByCategory(CATALOG, 'HTTP')).toHaveLength(1);
    expect(groupByCategory(CATALOG, 'tamtree.wait')[0][1][0].display_name).toBe('Wait');
    expect(groupByCategory(CATALOG, 'by hand')[0][1][0].display_name).toBe('Manual Trigger');
    expect(groupByCategory(CATALOG, 'no-such-step')).toHaveLength(0);
  });
});

describe('NodePalette', () => {
  it('offers the knowledge search step and finds it by plain-language search (P2.2)', () => {
    // Palette entries are manifest-driven, so this pins the *copy* rather than
    // any code path: an author looking for RAG searches "knowledge base", not
    // "retrieval", and the description is what has to match it.
    const rag = manifest({
      name: 'tamtree.knowledge_search',
      display_name: 'Knowledge search',
      category: 'Core',
      description: 'Look up your knowledge base and pass the best matches to the next step.',
    });
    const manifests = new Map([...CATALOG, rag].map((entry) => [entry.name, entry]));
    render(
      <NodePalette
        flowType="pipeline"
        definition={PIPELINE_DEF}
        manifests={manifests}
        onAdd={() => {}}
      />,
    );
    expect(screen.getByRole('button', { name: 'Knowledge search' })).toHaveAttribute(
      'title',
      rag.description,
    );

    fireEvent.change(screen.getByRole('searchbox', { name: 'Search steps' }), {
      target: { value: 'knowledge base' },
    });
    expect(screen.getByRole('button', { name: 'Knowledge search' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'HTTP Request' })).toBeNull();
  });

  it('renders every category group and step', () => {
    render(
      <NodePalette
        flowType="pipeline"
        definition={PIPELINE_DEF}
        manifests={MANIFESTS}
        onAdd={() => {}}
      />,
    );
    for (const label of ['Apps', 'Core', 'Logic']) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    for (const step of ['HTTP Request', 'If', 'Wait', 'Manual Trigger']) {
      expect(screen.getByRole('button', { name: step })).toBeInTheDocument();
    }
  });

  it('badges a declarative node so its provenance is visible (H6)', () => {
    // Provenance, not capability: it drags, drops and configures exactly like
    // the code-tier entry beside it — the badge says where it came from, which
    // is the one thing you cannot tell by looking.
    const catalog = [
      ...CATALOG,
      manifest({
        name: 'custom.acme-tickets',
        display_name: 'Acme Tickets',
        category: 'Apps',
        tier: 'declarative',
      }),
    ];
    render(
      <NodePalette
        flowType="pipeline"
        definition={PIPELINE_DEF}
        manifests={new Map(catalog.map((entry) => [entry.name, entry]))}
        onAdd={() => {}}
      />,
    );
    expect(screen.getByRole('button', { name: /Acme Tickets/ })).toHaveTextContent('YAML');
    expect(screen.getByRole('button', { name: /HTTP Request/ })).not.toHaveTextContent('YAML');
  });

  it('narrows the list from the search box and shows an empty state', () => {
    render(
      <NodePalette
        flowType="pipeline"
        definition={PIPELINE_DEF}
        manifests={MANIFESTS}
        onAdd={() => {}}
      />,
    );
    const search = screen.getByLabelText('Search steps');

    fireEvent.change(search, { target: { value: 'if' } });
    expect(screen.getByRole('button', { name: 'If' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Wait' })).not.toBeInTheDocument();
    expect(screen.queryByText('Apps')).not.toBeInTheDocument();

    fireEvent.change(search, { target: { value: 'zzz' } });
    expect(screen.getByText(/No steps match/)).toBeInTheDocument();
  });

  it('adds on click', () => {
    const onAdd = vi.fn();
    render(<NodePalette flowType="pipeline" definition={PIPELINE_DEF} manifests={MANIFESTS} onAdd={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: 'If' }));
    expect(onAdd).toHaveBeenCalledWith(MANIFESTS.get('tamtree.if'));
  });

  it('marks drags with the palette payload', () => {
    render(
      <NodePalette
        flowType="pipeline"
        definition={PIPELINE_DEF}
        manifests={MANIFESTS}
        onAdd={() => {}}
      />,
    );
    const setData = vi.fn();
    fireEvent.dragStart(screen.getByRole('button', { name: 'If' }), {
      dataTransfer: { setData, effectAllowed: '' },
    });
    expect(setData).toHaveBeenCalledWith('application/tamtree-node', 'tamtree.if');
  });
});

const AGENT = manifest({
  name: 'tamtree.agent',
  display_name: 'Agent',
  category: 'AI',
  kind: 'ai_root',
});
const CREW_MANIFESTS = new Map([...MANIFESTS, [AGENT.name, AGENT]]);

function agentNode(agentId?: string): NodeInstance {
  return {
    id: 'lead',
    type: 'tamtree.agent',
    type_version: 1,
    params: agentId ? { agent_id: agentId } : {},
    position: [0, 0],
    settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
    credentials: {},
  };
}

function crewDef(nodes: NodeInstance[] = []): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes,
    connections: [],
    nodes_in_order: nodes.map((n) => n.id),
  };
}

describe('NodePalette — crew mode', () => {
  it('shows the "Build your crew" header and the lead', () => {
    render(
      <MemoryRouter>
        <NodePalette
          flowType="crew"
          definition={crewDef()}
          manifests={CREW_MANIFESTS}
          onAdd={() => {}}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Build your crew')).toBeInTheDocument();
    expect(screen.getByText('Lead agent')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Agent' })).toBeEnabled();
    // no pipeline steps leak into crew mode
    expect(screen.queryByRole('button', { name: 'HTTP Request' })).not.toBeInTheDocument();
  });

  it('offers no link out of the workflow, with or without an agent (Task 3.2b)', () => {
    render(
      <MemoryRouter>
        <NodePalette
          flowType="crew"
          definition={crewDef([agentNode('ag-1')])}
          manifests={CREW_MANIFESTS}
          onAdd={() => {}}
        />
      </MemoryRouter>,
    );
    // The lead is taken, so it's disabled — and the seven "Attach to the lead"
    // cards that used to navigate to /agents/ag-1 are gone. Capabilities are
    // configured on the canvas now (read-through tiles → config drawer).
    expect(screen.getByRole('button', { name: 'Agent' })).toBeDisabled();
    expect(screen.queryByText('Attach to the lead')).not.toBeInTheDocument();
    expect(screen.queryAllByRole('link')).toHaveLength(0);
  });
});

// R2-F-013, and the surviving part of R2-F-001: the footer hint used to be
// one sentence regardless of state, including once the lead already had an
// agent bound — which is what led run-02 to file a false P0 believing the
// agent picker didn't exist.
describe('NodePalette — crew hint reflects lead state', () => {
  it('with no lead node, prompts to add one', () => {
    render(
      <MemoryRouter>
        <NodePalette flowType="crew" definition={crewDef()} manifests={CREW_MANIFESTS} onAdd={() => {}} />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Add the lead agent/)).toBeInTheDocument();
  });

  it('with an unbound lead, prompts to select it', () => {
    render(
      <MemoryRouter>
        <NodePalette
          flowType="crew"
          definition={crewDef([agentNode()])}
          manifests={CREW_MANIFESTS}
          onAdd={() => {}}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Select the lead to choose which agent it is.')).toBeInTheDocument();
    expect(screen.queryByText(/Add the lead agent/)).not.toBeInTheDocument();
  });

  it('with a bound lead, points at the capability tiles instead of asking to add or select it', () => {
    render(
      <MemoryRouter>
        <NodePalette
          flowType="crew"
          definition={crewDef([agentNode('ag-1')])}
          manifests={CREW_MANIFESTS}
          onAdd={() => {}}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText(/tools and skills/)).toBeInTheDocument();
    expect(screen.queryByText(/Add the lead agent/)).not.toBeInTheDocument();
    expect(screen.queryByText('Select the lead to choose which agent it is.')).not.toBeInTheDocument();
  });
});
