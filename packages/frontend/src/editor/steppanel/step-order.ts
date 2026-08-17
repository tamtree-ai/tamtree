/**
 * C8 — the order `◂ parity` / `combine ▸` / `step 3 of 6` walk.
 *
 * The panel's step-to-step navigation exists so a six-step flow is reviewable
 * without returning to the canvas between each. That promise only holds if the
 * order is the order the flow *runs* in. The obvious source — the `nodes`
 * array — is creation order, so a step added last but wired first would be
 * "step 6 of 6" while being the first thing that executes, and `▸` would walk
 * the flow in the order somebody happened to drag tiles onto a canvas.
 *
 * So: a topological sort, which is the same shape the engine's own scheduling
 * has. Two properties matter more than the sort itself:
 *
 * - **It is total and stable.** Every node appears exactly once, and ties break
 *   by the caller's order, so two runs of this over one flow agree. A nav that
 *   renumbers steps between renders is worse than one in creation order.
 * - **A cycle degrades, it does not throw.** The editor lets you build a cyclic
 *   graph (it is a draft, and the validator complains later); the nav still has
 *   to say something. Nodes left unvisited by Kahn's algorithm are appended in
 *   the caller's order. The nav is then not execution order — but it is still
 *   complete, and a cyclic flow has no execution order to be right about.
 */

export interface EdgeLike {
  source: string;
  target: string;
}

/**
 * `nodeIds` in execution order — ancestors before descendants, ties and cycles
 * falling back to the given order.
 */
export function stepOrder(nodeIds: readonly string[], edges: readonly EdgeLike[]): string[] {
  const known = new Set(nodeIds);
  const indegree = new Map<string, number>(nodeIds.map((id) => [id, 0]));
  const outgoing = new Map<string, string[]>();

  for (const edge of edges) {
    // An edge to or from a node that is not in the list (mid-delete, or a
    // subflow's internal edge) cannot contribute an ordering constraint over
    // nodes we are sorting, and counting it would strand its target at
    // indegree 1 forever.
    if (!known.has(edge.source) || !known.has(edge.target)) continue;
    if (edge.source === edge.target) continue;
    const from = outgoing.get(edge.source);
    if (from) from.push(edge.target);
    else outgoing.set(edge.source, [edge.target]);
    indegree.set(edge.target, (indegree.get(edge.target) ?? 0) + 1);
  }

  // Kahn's, with the ready set kept in the caller's order rather than a heap:
  // stability is the property this needs, and `nodeIds` is short enough that
  // the scan costs nothing worth optimising.
  const ordered: string[] = [];
  const emitted = new Set<string>();
  let progressed = true;
  while (progressed) {
    progressed = false;
    for (const id of nodeIds) {
      if (emitted.has(id) || (indegree.get(id) ?? 0) > 0) continue;
      emitted.add(id);
      ordered.push(id);
      progressed = true;
      for (const next of outgoing.get(id) ?? []) {
        indegree.set(next, (indegree.get(next) ?? 0) - 1);
      }
    }
  }

  // Whatever a cycle held back, in the caller's order.
  for (const id of nodeIds) if (!emitted.has(id)) ordered.push(id);
  return ordered;
}

export interface StepNeighbours {
  /** 1-based position, for `step 3 of 6`. `0` when the id is not in the list. */
  position: number;
  total: number;
  previous: string | null;
  next: string | null;
}

/** Where `id` sits in `order`, and what `◂` / `▸` should reach. */
export function stepNeighbours(id: string, order: readonly string[]): StepNeighbours {
  const index = order.indexOf(id);
  if (index < 0) return { position: 0, total: order.length, previous: null, next: null };
  return {
    position: index + 1,
    total: order.length,
    // No wrapping. `▸` on the last step going back to the first would make
    // "step 6 of 6" a lie about where you are about to land, and the flow has
    // ends worth feeling.
    previous: index > 0 ? order[index - 1] : null,
    next: index < order.length - 1 ? order[index + 1] : null,
  };
}
