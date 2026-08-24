/**
 * flow-hierarchy — who runs whom, derived from one `['flows']` payload
 * (workflow-v3 phase 2, T2.3).
 *
 * `/flows` used to list a loop body as an indistinguishable sibling of the flow
 * that owns it — same row shape, same level, the only hint being an auto-name
 * like "Support triage — loop body". This module turns the flat listing into
 * the parent/child structure the page renders: parents keep their place, the
 * children they run are tucked underneath, and nothing is lost on the way.
 *
 * Pure and UI-free (IC5) so the classification is unit-tested without mounting
 * a page, and composed *over* `listPipeline` rather than folded into it —
 * grouping is a fifth concern on top of filter/pin/sort/page, and that module's
 * own header says what does not belong inside it.
 *
 * Three rules earn their place, because each one covers a flow that would
 * otherwise vanish from a page that only ever hides children:
 *
 * - **Dangling ids are ignored.** `sub_workflow_ids` is derived from the
 *   definition and keeps the id of a deleted flow. A child that is not in the
 *   listing cannot be nested under anything, so it is simply not a child.
 * - **A shared child appears under every parent that runs it**, rather than
 *   being assigned to one. Two flows really do both run it; picking a winner
 *   would hide that from whichever parent lost.
 * - **An orphan stays top-level.** A sub-workflow nobody runs yet has no
 *   parent to nest under, and hiding it would strand a real flow with no way
 *   to reach it.
 */

import type { StudioFlow } from './flows';

/** One child row under a parent, with the fact the row needs to badge itself. */
export interface FlowChild {
  readonly flow: StudioFlow;
  /** How many listed parents run this child. `> 1` earns the "shared" badge. */
  readonly parentCount: number;
  /** Package name when this row is a sibling from the same template install,
   *  not a sub-workflow the parent runs. */
  readonly fromTemplate?: string;
}

export interface FlowHierarchy {
  /** The rows `/flows` shows at the top level: everything except flows that
   *  are run by at least one listed parent, in the input's order. */
  readonly topLevel: readonly StudioFlow[];
  /** Children by parent id, in the parent's `sub_workflow_ids` order. Parents
   *  with no *resolvable* child are absent, so `.get(id)?.length` is the
   *  chevron's condition and a parent whose only reference dangles correctly
   *  gets no chevron. */
  readonly childrenOf: ReadonlyMap<string, readonly FlowChild[]>;
  /** Every listed parent of a child, by child id — what the "in ‹parent›"
   *  context chip reads when search flattens the tree. */
  readonly parentsOf: ReadonlyMap<string, readonly StudioFlow[]>;
  /** Sub-workflows nobody runs. A subset of `topLevel`, flagged so the page
   *  can mark them rather than let them read as ordinary flows. */
  readonly orphanIds: ReadonlySet<string>;
}

export function buildFlowHierarchy(flows: readonly StudioFlow[]): FlowHierarchy {
  const byId = new Map(flows.map((flow) => [flow.id, flow]));

  // A flow does not run itself. A self-reference is a broken definition rather
  // than a hierarchy, and treating it as one would hide the flow under itself.
  const parentsOf = new Map<string, StudioFlow[]>();
  for (const parent of flows) {
    for (const childId of dedupe(parent.sub_workflow_ids ?? [])) {
      if (childId === parent.id) continue;
      if (!byId.has(childId)) continue;
      const parents = parentsOf.get(childId);
      if (parents) parents.push(parent);
      else parentsOf.set(childId, [parent]);
    }
  }

  const childrenOf = new Map<string, FlowChild[]>();
  for (const parent of flows) {
    const children: FlowChild[] = [];
    for (const childId of dedupe(parent.sub_workflow_ids ?? [])) {
      if (childId === parent.id) continue;
      const child = byId.get(childId);
      if (!child) continue;
      children.push({ flow: child, parentCount: parentsOf.get(childId)?.length ?? 1 });
    }
    if (children.length > 0) childrenOf.set(parent.id, children);
  }

  const topLevelUnnested = flows.filter((flow) => !parentsOf.has(flow.id));
  const orphanIds = new Set(
    topLevelUnnested.filter((flow) => flow.has_subworkflow_trigger).map((flow) => flow.id),
  );

  /* Template siblings: two or more *top-level* flows from the same install
     (a package's daily-triage + escalation-crew, not a loop body already nested
     under its parent). The first in listing order keeps its place; the rest
     tuck under it with a "from ‹package›" mark so they are not indistinguishable
     siblings of unrelated drafts. */
  const byInstall = new Map<string, StudioFlow[]>();
  for (const flow of topLevelUnnested) {
    const installId = flow.template_install_id;
    if (!installId) continue;
    const group = byInstall.get(installId);
    if (group) group.push(flow);
    else byInstall.set(installId, [flow]);
  }
  const nestedByInstall = new Set<string>();
  for (const members of byInstall.values()) {
    if (members.length < 2) continue;
    const [head, ...rest] = members;
    if (!head) continue;
    const extra: FlowChild[] = rest.map((flow) => ({
      flow,
      parentCount: 1,
      fromTemplate: flow.template_package_name || head.template_package_name || 'template',
    }));
    const existing = childrenOf.get(head.id) ?? [];
    childrenOf.set(head.id, [...existing, ...extra]);
    for (const flow of rest) nestedByInstall.add(flow.id);
  }
  const topLevel = topLevelUnnested.filter((flow) => !nestedByInstall.has(flow.id));

  return { topLevel, childrenOf, parentsOf, orphanIds };
}

/** Order-preserving de-duplication. One parent may run the same child from
 *  several steps; the server already returns a set, but the payload is not the
 *  only caller and a repeated row would render twice. */
function dedupe(ids: readonly string[]): string[] {
  return [...new Set(ids)];
}

/** Chevron copy for a nest that may mix sub-workflows and template siblings. */
export function nestToggleCopy(children: readonly FlowChild[]): string {
  const n = children.length;
  const templates = children.filter((child) => child.fromTemplate);
  if (n === 0) return '0 sub-workflows';
  if (templates.length === n) {
    const pkg = templates[0]?.fromTemplate ?? 'template';
    return `${n} from ${pkg}`;
  }
  if (templates.length === 0) {
    return `${n} sub-workflow${n === 1 ? '' : 's'}`;
  }
  return `${n} nested workflow${n === 1 ? '' : 's'}`;
}
