import { describe, expect, it } from 'vitest';

import {
  agentReadthrough,
  type ReadthroughAgent,
  type ReadthroughKind,
} from './agent-readthrough';

/** A fully-loaded lead: profile model, 3 tools, 2 skills, 1 KB, persona, memory,
 *  2 guardrails. Tests override fields as needed. */
function agent(overrides: Partial<ReadthroughAgent> = {}): ReadthroughAgent {
  return {
    id: 'agent_x',
    model_profile_name: 'Claude Sonnet',
    model_tier: null,
    persona_name: 'Warm support rep',
    memory_mode: 'long_term',
    tool_ids: ['orders', 'refunds', 'tickets'],
    skill_version_ids: ['sv1', 'sv2'],
    knowledge_base_ids: ['kb1'],
    policy_ids: ['p1', 'p2'],
    ...overrides,
  };
}

function detailFor(tiles: ReturnType<typeof agentReadthrough>, kind: ReadthroughKind): string {
  return tiles.find((tile) => tile.kind === kind)!.detail;
}

describe('agentReadthrough', () => {
  it('emits all seven facets in canvas order', () => {
    const tiles = agentReadthrough(agent());
    expect(tiles.map((tile) => tile.kind)).toEqual([
      'model',
      'tools',
      'skills',
      'knowledge',
      'persona',
      'memory',
      'guardrails',
    ]);
  });

  it('links each tile into the matching agent-detail section', () => {
    const tiles = agentReadthrough(agent({ id: 'agent_42' }));
    expect(tiles.find((t) => t.kind === 'tools')!.href).toBe('/agents/agent_42#agent-tools');
    expect(tiles.find((t) => t.kind === 'memory')!.href).toBe('/agents/agent_42#agent-memory');
  });

  it('prefers the model profile name, falling back to the collection then default', () => {
    expect(detailFor(agentReadthrough(agent()), 'model')).toBe('Claude Sonnet');
    const routed = agent({ model_profile_name: null, model_tier: 'deep' });
    // Named when the catalog is in hand...
    expect(
      detailFor(
        agentReadthrough(routed, { collections: [{ slug: 'deep', name: 'Deep' }] }),
        'model',
      ),
    ).toBe('Deep');
    // ...and the raw slug when it is not, rather than a guess at the name. The
    // collection may also simply be gone — the run still routes, to the
    // workspace default.
    expect(detailFor(agentReadthrough(routed), 'model')).toBe('deep');
    const bare = agentReadthrough(agent({ model_profile_name: null, model_tier: null }));
    expect(detailFor(bare, 'model')).toBe('Default model');
    // A model always resolves (workspace default), so its tile is never muted.
    expect(bare.find((t) => t.kind === 'model')!.empty).toBe(false);
  });

  it('surfaces the side-effecting (needs-approval) tool count from the catalog', () => {
    const tiles = agentReadthrough(agent(), {
      tools: [
        { id: 'orders', side_effecting: false },
        { id: 'refunds', side_effecting: true },
        { id: 'tickets', side_effecting: false },
      ],
    });
    expect(detailFor(tiles, 'tools')).toBe('3 · approval');
  });

  it('collapses to "count · approval" regardless of how many are risky, and omits it at zero', () => {
    const twoRisky = agentReadthrough(agent(), {
      tools: [
        { id: 'orders', side_effecting: true },
        { id: 'refunds', side_effecting: true },
        { id: 'tickets', side_effecting: false },
      ],
    });
    expect(detailFor(twoRisky, 'tools')).toBe('3 · approval');

    const noneRisky = agentReadthrough(agent(), {
      tools: [
        { id: 'orders', side_effecting: false },
        { id: 'refunds', side_effecting: false },
        { id: 'tickets', side_effecting: false },
      ],
    });
    expect(detailFor(noneRisky, 'tools')).toBe('3 tools');
  });

  it('falls back to a bare tool count without the catalog', () => {
    expect(detailFor(agentReadthrough(agent()), 'tools')).toBe('3 tools');
    expect(detailFor(agentReadthrough(agent({ tool_ids: ['only'] })), 'tools')).toBe('1 tool');
  });

  it('uses the strip’s own compact memory phrasing, not the Select’s fuller labels', () => {
    expect(detailFor(agentReadthrough(agent({ memory_mode: 'long_term' })), 'memory')).toBe(
      'Long-term',
    );
    expect(detailFor(agentReadthrough(agent({ memory_mode: 'conversation' })), 'memory')).toBe(
      'This chat only',
    );
  });

  it('marks empty facets muted with plain-language "none" copy', () => {
    const tiles = agentReadthrough(
      agent({
        tool_ids: [],
        skill_version_ids: [],
        knowledge_base_ids: [],
        policy_ids: [],
        persona_name: null,
        memory_mode: 'none',
      }),
    );
    const byKind = Object.fromEntries(tiles.map((tile) => [tile.kind, tile]));
    expect(byKind.tools.detail).toBe('No tools yet');
    expect(byKind.tools.empty).toBe(true);
    expect(byKind.skills.detail).toBe('No skills yet');
    expect(byKind.knowledge.detail).toBe('No knowledge yet');
    expect(byKind.persona.detail).toBe('No persona');
    expect(byKind.guardrails.detail).toBe('No guardrails');
    expect(byKind.memory.detail).toBe('Off');
    expect(byKind.memory.empty).toBe(true);
    for (const kind of ['tools', 'skills', 'knowledge', 'persona', 'guardrails', 'memory'] as const) {
      expect(byKind[kind].empty).toBe(true);
    }
  });

  it('pluralizes skills, knowledge and guardrails counts', () => {
    const tiles = agentReadthrough(
      agent({ skill_version_ids: ['s'], knowledge_base_ids: ['a', 'b'], policy_ids: ['p'] }),
    );
    const byKind = Object.fromEntries(tiles.map((tile) => [tile.kind, tile.detail]));
    expect(byKind.skills).toBe('1 skill');
    expect(byKind.knowledge).toBe('2 knowledge bases');
    expect(byKind.guardrails).toBe('1 guardrail');
  });
});
