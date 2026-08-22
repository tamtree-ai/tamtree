/**
 * The catalogue's shared vocabulary — pure and UI-free (IC5).
 *
 * It was `palette-mode`: what the left palette offered, per flow type. Both
 * palettes are gone now — the pipeline's rail in T4.3, the crew's column in
 * CF1.3 — and adding is `+`-driven on both canvases, through `AddStepDialog`
 * and `AddMemberDialog` over the shared `CataloguePicker` shell. What is left
 * here is the part neither of those wants to own twice:
 *
 * - **`groupByCategory` / `CATEGORY_ORDER`** — the taught order a catalogue is
 *   read in (IC3), still pinned by this module's test. It is a learner's ladder
 *   (what starts a flow → what does the work → how it branches → how it ships),
 *   not the alphabet, and it is one decision in one place because the step
 *   dialog's sections are the only thing that renders it now.
 * - **`crewLeadNode`** and the two refusal sentences a crew catalogue has to be
 *   able to say — a crew has exactly one lead (§17.10), and a member has
 *   nothing to delegate from until it exists.
 *
 * Deleted with the palettes, recorded so nobody rebuilds them: `paletteEntries`
 * and its `PaletteSection`/`PaletteItem` model, `PALETTE_HEADER`, and the crew
 * arm that made the whole crew catalogue *two rows* — the lead Agent, and a
 * dashed "Add member" action that appended a blank member. `AddMemberDialog`
 * is what replaces those two rows, and it offers your workspace agents besides.
 *
 * Also gone, from further back: an "Attach to the lead" section of seven links
 * into the agent's detail page, retired in Task 3.2b. The cards were styled as
 * draggable palette nodes but were hyperlinks that navigated off the workflow;
 * the label promised an attach action that never happened; it duplicated the
 * read-through strip with strictly less information; and its seven
 * disabled-until-lead cards pushed Members — the defining crew feature — below
 * the fold while palette search matched config links instead of nodes.
 * Capability configuration is owned by the read-through strip plus the
 * in-canvas config drawer (lead) and the inspector pickers (members).
 */

import { CREW_LEAD_TYPES } from './flow-lint';
import type { FlowDefinition, NodeInstance, NodeManifest } from './types';

/** Palette order for the first-party categories — a learner's ladder (what
 *  starts a flow → what does the work → how it branches → how it ships), not
 *  alphabetical. Categories not named here (plugin and declarative nodes)
 *  append afterwards in alphabetical order, so a third-party category can never
 *  displace a core section. Do not hard-code a plugin category into this list. */
export const CATEGORY_ORDER = [
  'Triggers',
  'AI',
  'Knowledge',
  'Logic',
  'Data',
  'Human',
  'Connectors',
  'Files & media',
  'Flow',
] as const;

const CATEGORY_RANK = new Map<string, number>(
  CATEGORY_ORDER.map((category, index) => [category, index]),
);

/** Rank in `CATEGORY_ORDER`; anything unlisted sorts after everything listed,
 *  and two unlisted categories fall back to alphabetical against each other. */
function compareCategories(a: string, b: string): number {
  const rankA = CATEGORY_RANK.get(a);
  const rankB = CATEGORY_RANK.get(b);
  if (rankA === undefined && rankB === undefined) return a.localeCompare(b);
  if (rankA === undefined) return 1;
  if (rankB === undefined) return -1;
  return rankA - rankB;
}

/** Every manifest, bucketed by category, in `CATEGORY_ORDER` and then by
 *  display name.
 *
 *  It used to take a `query` and filter as it grouped, because the palette
 *  searched and grouped in one pass. `CataloguePicker` owns search now — over
 *  items rather than manifests, so it can match a card the caller built out of
 *  something that is not a manifest at all — and this went back to doing one
 *  thing. */
export function groupByCategory(manifests: Iterable<NodeManifest>): [string, NodeManifest[]][] {
  const groups = new Map<string, NodeManifest[]>();
  for (const manifest of manifests) {
    const bucket = groups.get(manifest.category) ?? [];
    bucket.push(manifest);
    groups.set(manifest.category, bucket);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => compareCategories(a, b))
    .map(([category, items]) => [
      category,
      items.sort((a, b) => a.display_name.localeCompare(b.display_name)),
    ]);
}

/** Why the lead card is refused, and why the member cards are — the two
 *  sentences a crew catalogue has to be able to say out loud. Exported because
 *  a reason that only exists inside the component that renders it cannot be
 *  asserted anywhere else, and "disabled with a reason" is the rule these two
 *  strings *are*. */
export const CREW_ALREADY_HAS_LEAD = 'this crew already has a lead';
export const CREW_ADD_LEAD_FIRST = 'add the lead agent first';

/** The lead Agent node of a crew definition (the first node whose type is a
 *  crew lead), or null when the crew has none yet. */
export function crewLeadNode(
  definition: FlowDefinition,
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): NodeInstance | null {
  return definition.nodes.find((node) => leadTypes.has(node.type)) ?? null;
}
