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

  const topLevel = flows.filter((flow) => !parentsOf.has(flow.id));
  const orphanIds = new Set(
    topLevel.filter((flow) => flow.has_subworkflow_trigger).map((flow) => flow.id),
  );

  return { topLevel, childrenOf, parentsOf, orphanIds };
}

/** Order-preserving de-duplication. One parent may run the same child from
 *  several steps; the server already returns a set, but the payload is not the
 *  only caller and a repeated row would render twice. */
function dedupe(ids: readonly string[]): string[] {
  return [...new Set(ids)];
}
