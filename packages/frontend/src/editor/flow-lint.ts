/**
 * flow-lint — the editor's mirror of the server crew rules (§17.10,
 * `graph.py._check_crew`). Same rules, same copy, so the canvas can chip a
 * problem before the 422 comes back. The messages live in one table
 * (`CREW_LINT_COPY`) to keep the two implementations from drifting; parity with
 * the pytest matrix is asserted in `flow-lint.test.ts`.
 *
 * Pure and UI-free (IC5): topology in, `{nodeId, message}[]` out.
 */

import type { FlowDefinition, NodeManifest } from './types';

export interface FlowLintIssue {
  /** The node the issue anchors to, or null for a flow-level issue. */
  nodeId: string | null;
  message: string;
}

/** Plain-language copy (IC6), byte-for-byte the strings in `graph.py`. */
export const CREW_LINT_COPY = {
  noLead: 'add an Agent to this crew — a crew runs its lead agent',
  secondLead: 'a crew has one lead — remove or merge this second Agent',
  trigger: 'crews start from conversations (chat, API), not triggers — remove this step',
  deadStep: 'this step will never run — a crew runs its lead agent, not steps',
} as const;

/** The node types that count as a crew lead. The editor only ever handles the
 *  real registry, so this is `tamtree.agent` — identical to graph.py's
 *  `crew_lead_types` default (the server injects the same). */
export const CREW_LEAD_TYPES: ReadonlySet<string> = new Set(['tamtree.agent']);

export interface LintNode {
  id: string;
  type: string;
  kind: NodeManifest['kind'] | undefined;
}

/**
 * Crew topology lint (§17.10, WS5): exactly one lead Agent, no triggers, no
 * dead steps; `ai_sub` cluster attachments stay legal. A pipeline has no crew
 * rules, so a non-crew flow returns []. A node with an unknown manifest (kind
 * undefined) is left to the server's unknown-type issue, not double-reported.
 */
export function crewLint(
  flowType: FlowDefinition['flow_type'],
  nodes: LintNode[],
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): FlowLintIssue[] {
  if (flowType !== 'crew') return [];
  const issues: FlowLintIssue[] = [];
  const leads: string[] = [];
  for (const node of nodes) {
    if (node.kind === undefined) continue;
    if (node.kind === 'ai_root' && leadTypes.has(node.type)) {
      leads.push(node.id);
    } else if (node.kind === 'trigger') {
      issues.push({ nodeId: node.id, message: CREW_LINT_COPY.trigger });
    } else if (node.kind === 'ai_sub') {
      continue; // a cluster attachment on the lead — legal
    } else {
      issues.push({ nodeId: node.id, message: CREW_LINT_COPY.deadStep });
    }
  }
  if (leads.length === 0) {
    issues.push({ nodeId: null, message: CREW_LINT_COPY.noLead });
  } else {
    for (const extra of leads.slice(1)) {
      issues.push({ nodeId: extra, message: CREW_LINT_COPY.secondLead });
    }
  }
  return issues;
}

/** Convenience over a full definition + manifest map (parity tests, and any
 *  caller holding a FlowDefinition rather than live canvas nodes). */
export function crewLintDefinition(
  definition: FlowDefinition,
  manifests: Map<string, NodeManifest>,
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): FlowLintIssue[] {
  return crewLint(
    definition.flow_type,
    definition.nodes.map((node) => ({
      id: node.id,
      type: node.type,
      kind: manifests.get(node.type)?.kind,
    })),
    leadTypes,
  );
}
