/**
 * The anchor id of each agent-config section. One source of truth shared by
 * `AgentConfigSections` (which renders them, in both the page and the drawer
 * variant), the canvas read-through tiles, and the config drawer's facet
 * scroll — so a tile can never point at a section that isn't there.
 *
 * Lived in `editor/palette-mode.ts` until Task 3.1, when the sections it names
 * moved out of `AgentDetailPage` into this directory; the palette links that
 * were its original caller are gone (Task 3.2b).
 */

export const AGENT_SECTION_ANCHORS = {
  model: 'agent-model',
  tools: 'agent-tools',
  skills: 'agent-skills',
  knowledge: 'agent-knowledge',
  persona: 'agent-persona',
  memory: 'agent-memory',
  guardrails: 'agent-guardrails',
} as const;

/** The seven configurable agent facets — the keys of the anchor table. */
export type AgentFacet = keyof typeof AGENT_SECTION_ANCHORS;
