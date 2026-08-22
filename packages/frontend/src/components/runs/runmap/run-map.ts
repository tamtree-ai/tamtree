/**
 * §4.2 — the run as a picture, and what that picture is made of.
 *
 * **The map draws the canvas the author drew.** §8.4 assumed this phase needed
 * a layout pass, on the grounds that the prototype's left-to-right flexbox
 * strip breaks on the first `If`; the answer it reached for was the editor's
 * React Flow layout, read-only. That is what this is — and the layout pass
 * turned out not to exist, because **a published version's stored definition
 * keeps every node's `position`**. The author already placed these boxes. A map
 * that re-derived their arrangement would be drawing a different picture from
 * the one the person who wrote the workflow remembers, which is the opposite of
 * §2's second principle.
 *
 * So this module is a translation, not a layout: the executed definition plus
 * `run-graph.ts`'s verdicts, turned into cards and links a renderer can draw.
 * Every judgement in it is borrowed — `runGraph` for what the run did to each
 * step and each edge, `tileFor` (at the component) for the colour — because the
 * moment either is re-derived here the map and the canvas start telling
 * different stories about one run. That is F3's rule, and it is the same bug
 * E1/E2 were written to fix one level down.
 *
 * What is genuinely this map's own is the **connector label**: how many items
 * crossed. The canvas has never printed one — it is a picture of a workflow,
 * and this is a picture of a run.
 */

import type { EdgeRun, EdgeRunState, RunGraph, TileRunState } from '../../../editor/run-graph';
import type { Connection, FlowDefinition, NodeManifest } from '../../../editor/types';
import { statusWord, type RunOverallStatus } from '../runtree/run-detail';

/** One card on the map: everything drawing it needs and nothing about React
 *  Flow, so the rules below can be tested without a renderer. */
export interface RunMapCard {
  id: string;
  /** §4.3's name for this step. The caller resolves it, the same way the tree
   *  does, so the two surfaces cannot name one step two ways. */
  name: string;
  type: string;
  manifest?: NodeManifest;
  state: TileRunState;
  /** How many passes a loop step ran, for §4.2's `3 passes` chip. Absent for
   *  every other kind of step, and for a loop that never started. */
  passes?: number;
  /** How long this step took. The one number a picture of an *execution* can
   *  give that a picture of a workflow cannot — and, like `passes`, read off
   *  the tree rather than counted again here. `undefined` for a step that
   *  never ran, and for a run old enough not to have recorded one. */
  durationMs?: number;
  position: { x: number; y: number };
}

export interface RunMapLink {
  id: string;
  source: string;
  target: string;
  /** The port's own name where it is a choice the flow made — `true`,
   *  `rejected` — and nothing for `main`, which every edge would carry. */
  port?: string;
  state: EdgeRunState;
  /** §4.2's connector label: `42 items`, `0 items`, `not yet`. */
  label: string;
  /** What that label *is*: something that happened, a decision, or the absence
   *  of an answer. The renderer colours from this rather than reading the
   *  words back out of the label it was given. */
  tone: 'taken' | 'empty' | 'pending';
}

/**
 * How many items crossed this connector, in words.
 *
 * Three cases, and they are genuinely different — which is why the tone is a
 * separate field. `42 items` is what happened. `0 items` is a **decision the
 * flow made**, and on a failed run's map it is the most useful thing on screen.
 * `not yet` is the absence of an answer rather than an answer of zero, and
 * printing `0 items` over a step that has not run yet is precisely the lie this
 * distinction exists to avoid.
 *
 * `done` is `run-graph`'s pre-S2 heuristic — the source finished and the target
 * started, with no count to prove how much. It carried something, and the
 * honest label for "some, unmeasured" is the plural noun with no number.
 */
export function connectorLabel(edge: EdgeRun): Pick<RunMapLink, 'label' | 'tone'> {
  if (edge.count === undefined) {
    if (edge.state === 'done' || edge.state === 'taken') return { label: 'items', tone: 'taken' };
    return { label: 'not yet', tone: 'pending' };
  }
  return {
    label: `${edge.count.toLocaleString()} item${edge.count === 1 ? '' : 's'}`,
    tone: edge.count === 0 ? 'empty' : 'taken',
  };
}

export interface RunMapInput {
  definition: Pick<FlowDefinition, 'nodes' | 'connections'>;
  graph: RunGraph;
  /** How many passes each loop step ran, keyed by node id — the tree already
   *  counted them, so the map does not count them again. */
  passes?: ReadonlyMap<string, number>;
  /** How long each top-level step took, keyed by node id. Same seam and same
   *  reason as `passes`: the tree rolled a loop's passes and a sub-flow's rows
   *  into one duration per step, and a second sum here is a second answer. */
  durations?: ReadonlyMap<string, number>;
  manifestOf?: (type: string) => NodeManifest | undefined;
  nameOf: (nodeId: string) => string;
}

/** The same id `convert.ts` gives an edge, so a lookup in `graph.edges` finds
 *  the verdict the canvas painted from. Duplicated deliberately rather than
 *  imported: `convert.ts` is the editor's React Flow adapter and this module
 *  is meant to stay free of it. If the shape ever changes, this comment is
 *  where the second copy is. */
function linkId(connection: Connection): string {
  const { from_node, from_port, to_node, to_port } = connection;
  return `${from_node}.${from_port}->${to_node}.${to_port}`;
}

/**
 * The one adjustment made to the author's arrangement, and the reason it is not
 * a layout after all.
 *
 * A step occupies `NODE_SLOT_W` — 170px, the width of the **name** under the
 * tile rather than of the 60px tile itself, which is the canvas's own number
 * and the whole reason it is bigger than `TILE_SIZE`. At the canvas's own 200px
 * pitch that leaves 30px between steps, and the connector's `1 item` is wider
 * than that, so the label lands on top of the steps it sits between. The
 * browser showed exactly that.
 *
 * The canvas has no such problem because it draws no connector labels. This is
 * a picture of a run, and the label is the one thing on it that is genuinely
 * the map's own.
 *
 * Scaling the whole picture would change nothing: `fitView` zooms to fit, so a
 * uniform scale is undone the moment it is applied. Only the **ratio** of slot
 * width to spacing matters, and only the horizontal axis is under pressure. So
 * x alone is stretched, by the factor that restores a readable gap:
 * 170 + 130 = 1.5 × 200.
 *
 * (It was written for a 168px card, before the map adopted the canvas's tile —
 * within 2px of `NODE_SLOT_W`, which is why the number did not have to move.)
 *
 * Order, alignment and column structure all survive an affine scale, so this is
 * still the arrangement the author made. What it is not is a layout algorithm
 * deciding where things go.
 */
export const MAP_X_SCALE = 1.5;

export function runMapCards(input: RunMapInput): RunMapCard[] {
  return input.definition.nodes.map((node) => ({
    id: node.id,
    name: input.nameOf(node.id),
    type: node.type,
    manifest: input.manifestOf?.(node.type),
    state: input.graph.nodes[node.id] ?? 'idle',
    passes: input.passes?.get(node.id),
    durationMs: input.durations?.get(node.id),
    position: { x: node.position[0] * MAP_X_SCALE, y: node.position[1] },
  }));
}

export function runMapLinks(input: RunMapInput): RunMapLink[] {
  return input.definition.connections.map((connection) => {
    const id = linkId(connection);
    const edge: EdgeRun = input.graph.edges[id] ?? { state: 'idle' };
    return {
      id,
      source: connection.from_node,
      target: connection.to_node,
      port: connection.from_port === 'main' ? undefined : connection.from_port,
      state: edge.state,
      ...connectorLabel(edge),
    };
  });
}

/**
 * A card's state in the run's own words — D-V1's set, not a second one.
 *
 * `TileRunState` is the canvas's vocabulary for a *tile*; `statusWord` owns the
 * words a reader sees. Mapping between them here rather than writing seven new
 * strings is the whole point: change what the badge on `/runs` says and this
 * changes with it. `idle` is the one that needs the run's own state to answer —
 * *Queued* while the run is in flight, *Didn't run* once it is over — which is
 * exactly the split `statusWord` was given `runFinished` for.
 */
export function cardStateWord(state: TileRunState, runFinished: boolean): string {
  const asRun: Record<TileRunState, RunOverallStatus> = {
    idle: 'idle',
    /* Also `idle`, and not a mistake: `queued` is not a run status at all —
       `statusWord` reads *"nothing has run here"* and lets `runFinished` decide
       whether that is a promise (`Queued`) or a fact (`Didn't run`). A tile is
       only ever `queued` while the run is in flight, so the two agree. */
    queued: 'idle',
    running: 'running',
    waiting: 'awaiting_human',
    succeeded: 'succeeded',
    failed: 'failed',
    skipped: 'skipped',
  };
  return statusWord(asRun[state], runFinished);
}

/**
 * How many passes each loop step ran, from the tree the page already built.
 *
 * Read off the model rather than counted from `run_steps` again: the tree is
 * the thing that decided what a pass *is* (`run-tree.ts` splits a loop into the
 * loop and its passes for exactly this reason), and a second count would be a
 * second answer waiting to disagree with it. Top level only — a loop inside a
 * sub-flow has no card on this map to carry a chip.
 */
export function loopPasses(root: { children?: readonly { kind: string; path: string; children?: readonly unknown[] }[] } | null): Map<string, number> {
  const out = new Map<string, number>();
  for (const child of root?.children ?? []) {
    if (child.kind === 'loop') out.set(child.path, (child.children ?? []).length);
  }
  return out;
}

/**
 * How long each top-level step took, from the same tree.
 *
 * Off the model for the same reason as `loopPasses`: the tree is what decided
 * that a loop's forty passes are one step and that a sub-flow's twelve rows are
 * one step, and it rolled their durations up accordingly (`finalize`). Summing
 * `run_steps` again here would give a different number for exactly the rows a
 * reader is most likely to be looking at.
 *
 * Top level only — a step inside a sub-flow has no tile on this map to print a
 * duration under.
 */
export function stepDurations(
  root: { children?: readonly { path: string; durationMs?: number }[] } | null,
): Map<string, number> {
  const out = new Map<string, number>();
  for (const child of root?.children ?? []) {
    if (child.durationMs !== undefined) out.set(child.path, child.durationMs);
  }
  return out;
}
