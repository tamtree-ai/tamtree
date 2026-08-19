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

/**
 * Find an anchor and make sure it is actually visible before a caller
 * `scrollIntoView`s it. A closed native `<details>` hides its content from
 * layout entirely, so an anchor inside one resolves in the DOM (the id exists)
 * but scrolling to it is a no-op. Opening the ancestor first is what makes
 * "every anchor id resolves in both variants" true in practice, not just in
 * `querySelector`.
 *
 * **`memory` is the only facet still inside the Advanced-settings
 * `<Disclosure>`** — phase E moved `model` out to a top-level section of its
 * own. The lookup stays id-agnostic rather than being narrowed to `memory`:
 * `closest('details')` simply finds nothing for a top-level anchor, and an
 * id-agnostic helper is what keeps this correct the next time a section moves
 * in or out of a disclosure.
 *
 * Setting `.open` directly (rather than lifting Disclosure into controlled
 * state) is safe: React only writes the `open` attribute when the
 * `defaultOpen` prop it was given changes, so this direct DOM write survives
 * later re-renders of the surrounding form.
 */
export function revealAgentAnchor(root: ParentNode, id: string): HTMLElement | null {
  const el = root.querySelector<HTMLElement>(`#${id}`);
  if (!el) return null;
  const details = el.closest('details');
  if (details && !details.open) details.open = true;
  return el;
}
