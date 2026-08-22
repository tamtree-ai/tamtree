/**
 * palette-mode — what the left palette offers, per flow type (CV2). Pure and
 * UI-free (IC5): `(flowType, manifests, definition)` in, sections out;
 * `NodePalette` only renders them.
 *
 * - **pipeline** reproduces today's category grouping exactly (IC3 — pinned
 *   against `groupByCategory` in the test), so the pipeline editor is
 *   behaviourally identical, minus the crew lead: it only runs inside a crew,
 *   so offering it in a pipeline only ever produced a run-time failure.
 * - **crew** offers exactly the two things that create canvas objects: the
 *   single lead Agent, and members. No trigger/action manifests in crew mode, so
 *   the palette can no longer offer a dead node (the 1.2 validation is the
 *   backstop).
 *
 * It also held an "Attach to the lead" section of seven links into the agent's
 * detail page, retired in Task 3.2b. Recorded so nobody rebuilds it: the cards
 * were styled as draggable palette nodes but were hyperlinks that navigated off
 * the workflow; the label promised an attach action that never happened; it
 * duplicated the read-through strip with strictly less information; and its
 * seven disabled-until-lead cards pushed Members — the defining crew feature —
 * below the fold while palette search matched config links instead of nodes.
 * Capability configuration is owned by the read-through strip plus the in-canvas
 * config drawer (lead) and the inspector pickers (members).
 */

import { CREW_LEAD_TYPES } from './flow-lint';
import type { FlowDefinition, NodeInstance, NodeManifest } from './types';

// -- pipeline: category grouping (the pure home of NodePalette's grouping) ------

function matches(manifest: NodeManifest, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return (
    manifest.display_name.toLowerCase().includes(needle) ||
    manifest.name.toLowerCase().includes(needle) ||
    manifest.description.toLowerCase().includes(needle)
  );
}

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

export function groupByCategory(
  manifests: Iterable<NodeManifest>,
  query = '',
): [string, NodeManifest[]][] {
  const groups = new Map<string, NodeManifest[]>();
  for (const manifest of manifests) {
    if (!matches(manifest, query)) continue;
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

// -- the section/item model NodePalette renders --------------------------------

/** A palette item that drops a new node onto the canvas (drag or click). */
export interface PaletteNodeItem {
  itemKind: 'node';
  manifest: NodeManifest;
  disabled: boolean;
  /** Why it can't be added right now (crew already has a lead). */
  disabledReason?: string;
}

/** A crew action item — clicking it runs a canvas action (e.g. "Add member"
 *  appends a member to the lead), rather than dropping a node or navigating. */
export interface PaletteActionItem {
  itemKind: 'action';
  key: string;
  label: string;
  glyph: string;
  action: 'add-member';
  disabled: boolean;
  disabledReason?: string;
}

export type PaletteItem = PaletteNodeItem | PaletteActionItem;

export interface PaletteSection {
  key: string;
  title: string;
  items: PaletteItem[];
}

/** Panel header per flow type (IC6 plain language). */
export const PALETTE_HEADER: Record<FlowDefinition['flow_type'], string> = {
  pipeline: 'Add a step',
  crew: 'Build your crew',
};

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

function pipelineSections(
  manifests: Iterable<NodeManifest>,
  query: string,
  leadTypes: ReadonlySet<string>,
): PaletteSection[] {
  // The crew lead only runs inside a crew (§17.10) — dropping one in a pipeline
  // published fine and then died at run time, so it is no longer offered here.
  // The pipeline-facing agent tiles are Agent step (one agent, one call) and
  // Crew step (a whole crew as one step).
  const offered = [...manifests].filter((manifest) => !leadTypes.has(manifest.name));
  return groupByCategory(offered, query).map(([category, items]) => ({
    key: category,
    title: category,
    items: items.map((manifest) => ({ itemKind: 'node', manifest, disabled: false })),
  }));
}

function crewSections(
  manifests: Map<string, NodeManifest>,
  definition: FlowDefinition,
  query: string,
  leadTypes: ReadonlySet<string>,
): PaletteSection[] {
  const sections: PaletteSection[] = [];

  // Lead agent — the single crew lead. Only the real Agent manifest; disabled
  // once the crew already has one (a crew has exactly one lead — §17.10).
  const leadManifest = [...manifests.values()].find(
    (manifest) => manifest.kind === 'ai_root' && leadTypes.has(manifest.name),
  );
  if (leadManifest && matches(leadManifest, query)) {
    const hasLead = crewLeadNode(definition, leadTypes) !== null;
    sections.push({
      key: 'lead',
      title: 'Lead agent',
      items: [
        {
          itemKind: 'node',
          manifest: leadManifest,
          disabled: hasLead,
          ...(hasLead ? { disabledReason: CREW_ALREADY_HAS_LEAD } : {}),
        },
      ],
    });
  }

  // Members — the defining feature of a crew (Task 2.2). "Add member" appends a
  // blank member to the lead's `params.members`; disabled until a lead exists.
  const hasLead = crewLeadNode(definition, leadTypes) !== null;
  const addMemberLabel = 'Add member';
  if (!query.trim() || addMemberLabel.toLowerCase().includes(query.trim().toLowerCase())) {
    sections.push({
      key: 'members',
      title: 'Members',
      items: [
        {
          itemKind: 'action',
          key: 'add-member',
          label: addMemberLabel,
          glyph: '➕',
          action: 'add-member',
          disabled: !hasLead,
          ...(!hasLead ? { disabledReason: CREW_ADD_LEAD_FIRST } : {}),
        },
      ],
    });
  }

  return sections;
}

/**
 * The palette sections for a flow, keyed on its type. `query` filters items the
 * same way the pipeline search always has.
 */
export function paletteEntries(
  flowType: FlowDefinition['flow_type'],
  manifests: Map<string, NodeManifest>,
  definition: FlowDefinition,
  query = '',
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): PaletteSection[] {
  if (flowType === 'crew') {
    return crewSections(manifests, definition, query, leadTypes);
  }
  return pipelineSections(manifests.values(), query, leadTypes);
}
