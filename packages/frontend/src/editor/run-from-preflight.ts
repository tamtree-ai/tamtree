/**
 * Run-from-here preflight — the earlier steps a "Run from here" will run
 * first, known before the button is pressed.
 *
 * A partial run executes the selected step and everything after it. A step
 * feeding that set with a pin is not run (its pin is the data); one without a
 * pin is run first, and so on back until a pin or the trigger
 * (`upstream_to_run` in `tamtree_engine/graph.py`). Those earlier steps can
 * send an email or call an API, so the footer names them before the press
 * rather than letting a "test this step" quietly do more than that.
 *
 * It mirrors the engine's rule step for step, because a notice that disagrees
 * with what the run does is worse than none:
 *
 * - only **data edges** count — the source's output port is `main` or `error`,
 *   or unknown (so its error still surfaces); an Agent's model or tool
 *   attachment is not something the run waits on;
 * - an **empty pin** is no pin.
 *
 * The engine stays the authority. This only decides what the footer says.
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

/** Ids of the upstream steps a run from `startId` runs first — no pin, walked
 *  back from the steps feeding the run, stopping at pins — sorted. */
export function stepsRunFirst(
  startId: string,
  nodeTypes: ReadonlyMap<string, string>,
  manifests: ReadonlyMap<string, NodeManifest>,
  edges: readonly PreflightEdge[],
  pinned: PinnedData,
): string[] {
  const dataEdges = edges.filter((edge) => {
    if (!nodeTypes.has(edge.source) || !nodeTypes.has(edge.target)) return false;
    const type = nodeTypes.get(edge.source);
    const port = (type ? manifests.get(type) : undefined)?.outputs.find(
      (spec) => spec.name === outputPort(edge.sourceHandle),
    );
    return port === undefined || DATA_PORT_TYPES.has(port.type);
  });
  const isPinned = (id: string) => Boolean(pinned[id]?.length);

  const outgoing = new Map<string, string[]>();
  const incoming = new Map<string, string[]>();
  for (const edge of dataEdges) {
    outgoing.set(edge.source, [...(outgoing.get(edge.source) ?? []), edge.target]);
    incoming.set(edge.target, [...(incoming.get(edge.target) ?? []), edge.source]);
  }

  // The start step and everything after it: these run anyway.
  const included = new Set([startId]);
  const queue = [startId];
  for (let head = 0; head < queue.length; head += 1) {
    for (const next of outgoing.get(queue[head]) ?? []) {
      if (included.has(next)) continue;
      included.add(next);
      queue.push(next);
    }
  }

  // Back from every step feeding that set, through the ones with no pin.
  const upstream = new Set<string>();
  const frontier = dataEdges
    .filter((edge) => included.has(edge.target) && !included.has(edge.source))
    .map((edge) => edge.source)
    .filter((id) => !isPinned(id));
  while (frontier.length > 0) {
    const id = frontier.pop()!;
    if (upstream.has(id) || included.has(id)) continue;
    upstream.add(id);
    frontier.push(...(incoming.get(id) ?? []).filter((source) => !isPinned(source)));
  }
  return [...upstream].sort();
}

/** The footer's sentence for those steps. A trigger is left out: it only
 *  passes the test data through, so naming it would warn about nothing. */
export function runFirstNotice(
  runFirst: readonly string[],
  nodeTypes: ReadonlyMap<string, string>,
  manifests: ReadonlyMap<string, NodeManifest>,
): string | undefined {
  const named = runFirst.filter((id) => {
    const type = nodeTypes.get(id);
    return (type ? manifests.get(type) : undefined)?.kind !== 'trigger';
  });
  if (named.length === 0) return undefined;
  const names = named.join(', ');
  return named.length === 1
    ? `${names} has no data yet, so it runs first.`
    : `${names} have no data yet, so they run first.`;
}
