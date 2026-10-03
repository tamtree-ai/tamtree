/**
 * Run-from-here preflight — the steps a "Run from here" would be refused for,
 * known before the button is pressed.
 *
 * A partial run executes the selected step and everything after it; the steps
 * feeding that set do not run, so their data can only come from a pin. The
 * server refuses the run when one has none (`_check_partial_run`), and the
 * engine checks again. Learning that from a toast *after* the click — and, on
 * a Cloud Function step, after confirming a call to the customer's real
 * function — is the failure this module exists to prevent.
 *
 * It mirrors `partial_run_nodes` + `missing_pins` in `tamtree_engine/graph.py`
 * rule for rule, because a hint that disagrees with the server is worse than
 * none:
 *
 * - only **data edges** count — the source's output port is `main` or `error`,
 *   or unknown (so its error still surfaces); an Agent's model or tool
 *   attachment is not something the run waits on;
 * - a **trigger** is never missing: it has no inputs and passes through the
 *   request's test data (or one empty item), so an unpinned one simply runs.
 *
 * The server stays the authority. This only decides what the footer says.
 */

import type { NodeManifest, PinnedData } from './types';

const DATA_PORT_TYPES = new Set(['main', 'error']);

export interface PreflightEdge {
  source: string;
  target: string;
  sourceHandle?: string | null;
}

function outputPort(handle: string | null | undefined): string {
  if (!handle) return 'main';
  return handle.startsWith('out-') ? handle.slice('out-'.length) : handle;
}

/** Ids of the steps feeding a run from `startId` that have no data to give
 *  it — not pinned and not a trigger — sorted, as the server reports them. */
export function stepsMissingData(
  startId: string,
  nodeTypes: ReadonlyMap<string, string>,
  manifests: ReadonlyMap<string, NodeManifest>,
  edges: readonly PreflightEdge[],
  pinned: PinnedData,
): string[] {
  const manifestOf = (id: string) => {
    const type = nodeTypes.get(id);
    return type ? manifests.get(type) : undefined;
  };
  const dataEdges = edges.filter((edge) => {
    if (!nodeTypes.has(edge.source) || !nodeTypes.has(edge.target)) return false;
    const port = manifestOf(edge.source)?.outputs.find(
      (spec) => spec.name === outputPort(edge.sourceHandle),
    );
    return port === undefined || DATA_PORT_TYPES.has(port.type);
  });

  const outgoing = new Map<string, string[]>();
  for (const edge of dataEdges) {
    const list = outgoing.get(edge.source);
    if (list) list.push(edge.target);
    else outgoing.set(edge.source, [edge.target]);
  }
  const included = new Set([startId]);
  const queue = [startId];
  for (let head = 0; head < queue.length; head += 1) {
    for (const next of outgoing.get(queue[head]) ?? []) {
      if (included.has(next)) continue;
      included.add(next);
      queue.push(next);
    }
  }

  const missing = new Set<string>();
  for (const edge of dataEdges) {
    if (!included.has(edge.target) || included.has(edge.source)) continue;
    if (pinned[edge.source]?.length) continue;
    if (manifestOf(edge.source)?.kind === 'trigger') continue;
    missing.add(edge.source);
  }
  return [...missing].sort();
}

/** The footer's sentence for those steps: what is wrong, then the way out. */
export function missingDataReason(missing: readonly string[]): string | undefined {
  if (missing.length === 0) return undefined;
  const names = missing.join(', ');
  const [subject, verb, object] =
    missing.length === 1 ? [names, 'has', 'it'] : [names, 'have', 'each one'];
  return (
    `${subject} ${verb} no data for this step yet. Run the whole workflow once, ` +
    `then open ${object} and choose Pin output.`
  );
}
