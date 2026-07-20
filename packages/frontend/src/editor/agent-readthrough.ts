/**
 * agent-readthrough — the crew lead's capabilities, read straight off the
 * referenced registry agent and rendered as read-only tiles on the canvas
 * (Task 2.3, CV6). The lead's model / tools / skills / knowledge / persona /
 * memory / guardrails otherwise live only on `AgentDetailPage`, invisible from
 * the crew editor; this makes "what can this crew do?" answerable with zero
 * navigation, each tile a click-through into the right agent-detail section.
 *
 * Pure and React-free (IC5): the tile derivation — counts, the side-effecting
 * ("needs approval") tool count, and the plain-language memory label (IC6) — is
 * unit-tested here; the strip component just renders what this returns. The
 * agent object is read-only; nothing is edited on the canvas in v1 (IC7 — the
 * agent editor stays the single place to change attachments).
 */

import type { Agent } from '../lib/agents';
import { MEMORY_MODE_LABEL } from '../lib/memories';
import { MODEL_TIER_LABEL } from '../lib/routing';
import type { Tool } from '../lib/tools';
import { AGENT_SECTION_ANCHORS } from '../components/attachments/agent-anchors';

/** The seven read-through facets — the keys of the agent-config anchor table, so
 *  a tile and the section it opens can never disagree. */
export type ReadthroughKind = keyof typeof AGENT_SECTION_ANCHORS;

export interface ReadthroughTile {
  kind: ReadthroughKind;
  /** The facet name, e.g. "Tools". */
  label: string;
  /** Plain-language specifics, e.g. "3 tools · 1 needs approval". */
  detail: string;
  glyph: string;
  /** Deep link into the agent-detail section that edits this facet. */
  href: string;
  /** Nothing attached (an unset persona, zero tools…) — render muted. */
  empty: boolean;
}

/** The agent fields the read-through reads. A structural subset of `Agent` so
 *  callers — and tests — needn't build a whole agent. */
export type ReadthroughAgent = Pick<
  Agent,
  | 'id'
  | 'model_profile_name'
  | 'model_tier'
  | 'persona_name'
  | 'memory_mode'
  | 'tool_ids'
  | 'skill_version_ids'
  | 'knowledge_base_ids'
  | 'policy_ids'
>;

/** Catalogs that enrich bare id lists into plain-language detail. Optional: when
 *  a catalog is absent the affected tile falls back to a plain count. Pass the
 *  same react-query results the agent detail page already loads (key `['tools']`)
 *  so editing the agent invalidates and refreshes the canvas for free. */
export interface ReadthroughCatalogs {
  /** Tool risk lookup — lets the tools tile surface the side-effecting (approval)
   *  count, the one enrichment the demo calls out (`refunds✋`). */
  tools?: readonly Pick<Tool, 'id' | 'side_effecting'>[];
}

const META: Record<ReadthroughKind, { label: string; glyph: string }> = {
  model: { label: 'Model', glyph: '⚙️' },
  tools: { label: 'Tools', glyph: '🔧' },
  skills: { label: 'Skills', glyph: '📎' },
  knowledge: { label: 'Knowledge', glyph: '📚' },
  persona: { label: 'Persona', glyph: '🎭' },
  memory: { label: 'Memory', glyph: '🧠' },
  guardrails: { label: 'Guardrails', glyph: '🛡️' },
};

/** Canvas order — mirrors the palette's attach-item order. */
const READTHROUGH_ORDER: readonly ReadthroughKind[] = [
  'model',
  'tools',
  'skills',
  'knowledge',
  'persona',
  'memory',
  'guardrails',
];

function plural(count: number, noun: string, plate = `${noun}s`): string {
  return `${count} ${count === 1 ? noun : plate}`;
}

/** `{detail, empty}` for one facet, given the agent + catalogs. */
function facet(
  kind: ReadthroughKind,
  agent: ReadthroughAgent,
  catalogs: ReadthroughCatalogs,
): { detail: string; empty: boolean } {
  switch (kind) {
    case 'model':
      // A model always resolves (workspace default if unset), so never muted.
      if (agent.model_profile_name) return { detail: agent.model_profile_name, empty: false };
      if (agent.model_tier) return { detail: `${MODEL_TIER_LABEL[agent.model_tier]} tier`, empty: false };
      return { detail: 'Default model', empty: false };
    case 'tools': {
      const count = agent.tool_ids.length;
      if (count === 0) return { detail: 'No tools yet', empty: true };
      const risk = catalogs.tools;
      const risky = risk
        ? agent.tool_ids.filter((id) => risk.find((tool) => tool.id === id)?.side_effecting).length
        : 0;
      const base = plural(count, 'tool');
      return {
        detail: risky > 0 ? `${base} · ${risky} need${risky === 1 ? 's' : ''} approval` : base,
        empty: false,
      };
    }
    case 'skills': {
      const count = agent.skill_version_ids.length;
      return { detail: count === 0 ? 'No skills yet' : plural(count, 'skill'), empty: count === 0 };
    }
    case 'knowledge': {
      const count = agent.knowledge_base_ids.length;
      return {
        detail: count === 0 ? 'No knowledge yet' : plural(count, 'knowledge base'),
        empty: count === 0,
      };
    }
    case 'persona':
      return agent.persona_name
        ? { detail: agent.persona_name, empty: false }
        : { detail: 'No persona', empty: true };
    case 'memory':
      return { detail: MEMORY_MODE_LABEL[agent.memory_mode], empty: agent.memory_mode === 'none' };
    case 'guardrails': {
      const count = agent.policy_ids.length;
      return {
        detail: count === 0 ? 'No guardrails' : plural(count, 'guardrail'),
        empty: count === 0,
      };
    }
  }
}

/**
 * Derive the read-through tiles for a crew lead's referenced agent, in canvas
 * order. Deterministic in `(agent, catalogs)`; pass the tools catalog to get the
 * side-effecting approval count on the tools tile.
 */
export function agentReadthrough(
  agent: ReadthroughAgent,
  catalogs: ReadthroughCatalogs = {},
): ReadthroughTile[] {
  return READTHROUGH_ORDER.map((kind) => {
    const { detail, empty } = facet(kind, agent, catalogs);
    return {
      kind,
      label: META[kind].label,
      glyph: META[kind].glyph,
      detail,
      empty,
      href: `/agents/${agent.id}#${AGENT_SECTION_ANCHORS[kind]}`,
    };
  });
}

/** The copy shown in place of the strip before a lead agent is chosen. */
export const READTHROUGH_EMPTY_MESSAGE = 'Pick an agent to see what this crew can do.';
