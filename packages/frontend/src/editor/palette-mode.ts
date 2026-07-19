/**
 * palette-mode — what the left palette offers, per flow type (CV2). Pure and
 * UI-free (IC5): `(flowType, manifests, definition)` in, sections out;
 * `NodePalette` only renders them.
 *
 * - **pipeline** reproduces today's category grouping exactly (IC3 — pinned
 *   against `groupByCategory` in the test), so the pipeline editor is
 *   behaviourally identical.
 * - **crew** mirrors the demo's "Build your crew": a single lead Agent, links
 *   that attach capabilities on that agent (into its detail page), and — behind
 *   a flag until 2.2 wires the canvas — members. No trigger/action manifests in
 *   crew mode, so the palette can no longer offer a dead node (the 1.2
 *   validation is the backstop).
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
    .sort(([a], [b]) => a.localeCompare(b))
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

/** A crew "attach" item — a link into the lead agent's detail page, not a node
 *  you drag. `href` is null while there is no agent to attach to. */
export interface PaletteLinkItem {
  itemKind: 'link';
  key: string;
  label: string;
  glyph: string;
  href: string | null;
  disabled: boolean;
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

export type PaletteItem = PaletteNodeItem | PaletteLinkItem | PaletteActionItem;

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

/** Anchor ids the crew "attach" links target on `AgentDetailPage` — one source
 *  of truth shared with that page so a link can never point at a missing
 *  section. */
export const AGENT_SECTION_ANCHORS = {
  model: 'agent-model',
  tools: 'agent-tools',
  skills: 'agent-skills',
  knowledge: 'agent-knowledge',
  persona: 'agent-persona',
  memory: 'agent-memory',
  guardrails: 'agent-guardrails',
} as const;

type AttachKey = keyof typeof AGENT_SECTION_ANCHORS;

const ATTACH_ITEMS: readonly { key: AttachKey; label: string; glyph: string }[] = [
  { key: 'model', label: 'Model', glyph: '⚙️' },
  { key: 'tools', label: 'Tools', glyph: '🔧' },
  { key: 'skills', label: 'Skills', glyph: '📎' },
  { key: 'knowledge', label: 'Knowledge', glyph: '📚' },
  { key: 'persona', label: 'Persona', glyph: '🎭' },
  { key: 'memory', label: 'Memory', glyph: '🧠' },
  { key: 'guardrails', label: 'Guardrails', glyph: '🛡️' },
];

const CREW_ALREADY_HAS_LEAD = 'this crew already has a lead';
const CREW_PICK_AGENT_FIRST = 'pick an agent first';
const CREW_ADD_LEAD_FIRST = 'add the lead agent first';

/** The lead Agent node of a crew definition (the first node whose type is a
 *  crew lead), or null when the crew has none yet. */
export function crewLeadNode(
  definition: FlowDefinition,
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): NodeInstance | null {
  return definition.nodes.find((node) => leadTypes.has(node.type)) ?? null;
}

/** The agent id the lead references (`agent_id` param), or null when unset. */
export function crewLeadAgentId(
  definition: FlowDefinition,
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): string | null {
  const lead = crewLeadNode(definition, leadTypes);
  const id = lead?.params['agent_id'];
  return typeof id === 'string' && id.trim() ? id : null;
}

function pipelineSections(
  manifests: Iterable<NodeManifest>,
  query: string,
): PaletteSection[] {
  return groupByCategory(manifests, query).map(([category, items]) => ({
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

  // Attach to the lead — links into the referenced agent's detail page. Not
  // draggable nodes: the lead's capabilities live on the agent, not the canvas.
  const agentId = crewLeadAgentId(definition, leadTypes);
  const attach = ATTACH_ITEMS.filter(
    (item) => !query.trim() || item.label.toLowerCase().includes(query.trim().toLowerCase()),
  ).map<PaletteLinkItem>((item) => ({
    itemKind: 'link',
    key: item.key,
    label: item.label,
    glyph: item.glyph,
    href: agentId ? `/agents/${agentId}#${AGENT_SECTION_ANCHORS[item.key]}` : null,
    disabled: agentId === null,
    ...(agentId === null ? { disabledReason: CREW_PICK_AGENT_FIRST } : {}),
  }));
  if (attach.length > 0) {
    sections.push({ key: 'attach', title: 'Attach to the lead', items: attach });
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
 * same way the pipeline search always has; crew "attach" links filter by label.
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
  return pipelineSections(manifests.values(), query);
}
