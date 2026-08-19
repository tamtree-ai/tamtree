/**
 * agent-readthrough — the crew lead's capabilities, read straight off the
 * referenced registry agent and rendered as tiles on the canvas (Task 2.3,
 * CV6). The lead's model / tools / skills / knowledge / persona / memory /
 * guardrails otherwise live only on `AgentDetailPage`, invisible from the crew
 * editor; this makes "what can this crew do?" answerable with zero navigation,
 * each tile opening the right section — since Task 3.2, in a drawer over the
 * canvas rather than by navigating away (the IC7 revision recorded there).
 *
 * Pure and React-free (IC5): the tile derivation is unit-tested here and the
 * strip component just renders what this returns. The shared primitives — the
 * label/glyph/ink table, the count phrasing, the side-effecting ("needs
 * approval") count — moved to `readthrough-facets.ts` at Task 3.3, where the
 * member strip reuses them.
 */

import type { Agent } from '../lib/agents';
import type { MemoryMode } from '../lib/memories';
import { collectionLabel } from '../lib/model-collections';
import { AGENT_SECTION_ANCHORS } from '../components/attachments/agent-anchors';
import {
  agentFacetHref,
  countDetail,
  FACET_META,
  toolsDetail,
  type FacetDetail,
  type ReadthroughCatalogs,
  type ReadthroughKind,
  type ReadthroughTile,
} from './readthrough-facets';

export type { ReadthroughCatalogs, ReadthroughKind, ReadthroughTile };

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

/** Canvas order — most-asked facet first. */
const READTHROUGH_ORDER: readonly ReadthroughKind[] = [
  'model',
  'tools',
  'skills',
  'knowledge',
  'persona',
  'memory',
  'guardrails',
];

/** The strip's own compact phrasing for each memory mode — shorter than
 *  `MEMORY_MODE_LABEL` (the agent page's Advanced-settings Select uses the
 *  fuller "Full long-term memory" wording; that Select is untouched). Kept
 *  local to this module: the member strip has no memory facet to share it
 *  with. */
const STRIP_MEMORY_LABEL: Record<MemoryMode, string> = {
  none: 'Off',
  conversation: 'This chat only',
  summary: 'Summary',
  long_term: 'Long-term',
};

/** `{detail, empty}` for one facet, given the agent + catalogs. */
function facet(
  kind: ReadthroughKind,
  agent: ReadthroughAgent,
  catalogs: ReadthroughCatalogs,
): FacetDetail {
  switch (kind) {
    case 'model':
      // A model always resolves (workspace default if unset), so never muted.
      if (agent.model_profile_name) return { detail: agent.model_profile_name, empty: false };
      if (agent.model_tier)
        return {
          detail: collectionLabel(agent.model_tier, catalogs.collections),
          empty: false,
        };
      return { detail: 'Default model', empty: false };
    case 'tools':
      return toolsDetail(agent.tool_ids, catalogs);
    case 'skills':
      return countDetail(agent.skill_version_ids.length, 'skill', 'No skills yet');
    case 'knowledge':
      return countDetail(
        agent.knowledge_base_ids.length,
        'knowledge base',
        'No knowledge yet',
        'knowledge bases',
      );
    case 'persona':
      return agent.persona_name
        ? { detail: agent.persona_name, empty: false }
        : { detail: 'No persona', empty: true };
    case 'memory':
      return {
        detail: STRIP_MEMORY_LABEL[agent.memory_mode],
        empty: agent.memory_mode === 'none',
      };
    case 'guardrails':
      return countDetail(agent.policy_ids.length, 'guardrail', 'No guardrails');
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
      label: FACET_META[kind].label,
      glyph: FACET_META[kind].glyph,
      ink: FACET_META[kind].ink,
      detail,
      empty,
      href: agentFacetHref(agent.id, AGENT_SECTION_ANCHORS[kind]),
    };
  });
}

/** The copy shown in place of the strip before an agent is chosen — the crew
 *  lead or (W3) a pipeline `agent_step`, so this can't say "crew" specifically. */
export const READTHROUGH_EMPTY_MESSAGE = 'Pick an agent to see what it can do.';
