/**
 * Step Workbench 6.1 (G10): what changed since the run on screen.
 *
 * A step whose configuration differs from the definition the open run
 * executed is **changed since this run**: its recorded output is not what it
 * would produce now. Every step downstream of a changed step has a **stale
 * input**. Both are derived here, in the client, from the run's own definition
 * snapshot — never parsed out of a run status (`types.ts` `stale`).
 */
import type { FlowDefinition, NodeInstance } from './types';

/** The parts of a step that change what it does. Position and notes do not.
 *  Key order is not behaviour: the run's snapshot comes back from a JSONB
 *  column, which re-sorts every object's keys, so a plain `JSON.stringify`
 *  flagged untouched steps as changed. Empty, null and absent are one value
 *  for the same reason (`settings: {}` against no `settings`). */
function behaviour(node: NodeInstance): string {
  return JSON.stringify(
    canonical({
      type: node.type,
      params: node.params,
      settings: node.settings,
      credentials: node.credentials,
    }),
  );
}

function canonical(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canonical);
  if (value === null || typeof value !== 'object') return value;
  const out: Record<string, unknown> = {};
  for (const key of Object.keys(value as Record<string, unknown>).sort()) {
    const inner = canonical((value as Record<string, unknown>)[key]);
    if (inner === undefined || inner === null) continue;
    if (typeof inner === 'object' && !Array.isArray(inner) && Object.keys(inner).length === 0) continue;
    out[key] = inner;
  }
  return out;
}

export function changedSince(ran: FlowDefinition, draft: FlowDefinition): Set<string> {
  const before = new Map(ran.nodes.map((node) => [node.id, behaviour(node)]));
  const changed = new Set<string>();
  for (const node of draft.nodes) {
    const was = before.get(node.id);
    if (was === undefined || was !== behaviour(node)) changed.add(node.id);
  }
  return changed;
}

/** Steps fed, directly or not, by a changed step (excluding the changed ones). */
export function staleDownstream(
  changed: ReadonlySet<string>,
  connections: ReadonlyArray<{ from_node: string; to_node: string }>,
): Set<string> {
  const stale = new Set<string>();
  const frontier = [...changed];
  while (frontier.length > 0) {
    const current = frontier.pop()!;
    for (const edge of connections) {
      if (edge.from_node === current && !changed.has(edge.to_node) && !stale.has(edge.to_node)) {
        stale.add(edge.to_node);
        frontier.push(edge.to_node);
      }
    }
  }
  return stale;
}
