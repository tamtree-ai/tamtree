/**
 * A run's real shape, from the flat list of steps the server returns.
 *
 * `GET /api/runs/{id}/steps` answers in `step_index` order, and a flat list does
 * not so much hide a run's nesting as lie about it: a sub-flow's twelve steps
 * sit inline between the step that invoked them and the one after it, and a
 * loop's four hundred passes read as four hundred sibling steps of the parent
 * flow. Neither is what happened.
 *
 * The nesting is already on the wire, encoded in each row's `node_id`. A
 * sub-flow, a crew-as-node and every loop pass share their parent's run and
 * namespace their rows with a dot-terminated prefix (`step_prefix`, P4.10), so
 * `node_id` is a **path** through the run tree:
 *
 * ```
 * fetch                 a step of this flow
 * enrich                the step that invokes the `enrich` sub-flow
 * enrich.format         the `format` step inside it
 * batch                 the loop step
 * batch:3.send          the `send` step of the fourth pass
 * ```
 *
 * So this module is a parser, not a fetcher: the whole tree — nesting, loop
 * passes, arbitrary depth — arrives in one response, and no row is ever lazy.
 * (An earlier plan had a `child_run_id` on each step and a fetch per expand.
 * There is no child run: there is one run with prefixed rows.)
 *
 * Pure and synchronous on purpose. Everything here is `steps in, tree out` with
 * no React and no I/O, because this is the part that has to be right — a tree
 * that mis-nests a failure is worse than no tree — and the cheapest way to know
 * it is right is a unit test per rule.
 */

import { RUN_STEP_PASS_SEP, RUN_STEP_PATH_SEP, type StepOut } from '../../lib/flows';
import type { FlowDefinition, RunStatus } from '../types';

/**
 * What a row *is*, which decides its badge and how its children read.
 *
 * `run` is the synthetic root. `step` is one node's execution. `subrun` is the
 * body of a sub-flow or crew a step invoked; `loop` is a loop step's set of
 * passes and `iteration` is one pass. `loop` and `subrun` are separate kinds
 * rather than one "group" because they answer different questions — a sub-flow
 * asks *what did that other flow do*, a loop asks *which pass went wrong*.
 */
export type RunNodeKind = 'run' | 'step' | 'subrun' | 'loop' | 'iteration';

export interface RunNode {
  /** Unique within the tree, and stable across refetches — the row's path, or
   *  a derived one for the synthetic nodes. This is the React key and the
   *  expand-state key, which is why it may not be an array index. */
  id: string;
  kind: RunNodeKind;
  /** What the row prints. The bare node id for a step, the loop's id for a
   *  loop, `Pass N` for an iteration. */
  label: string;
  /** The qualified `node_id` this node covers — a real row's path for a step,
   *  the common prefix for a group. */
  path: string;
  /**
   * The canvas node id, set **only** when this row maps to a step of the flow
   * currently open. A step inside a sub-flow has a path but no `stepId`, and
   * that absence is load-bearing: it is what stops a tree click from selecting
   * an unrelated same-named node on this canvas (A5).
   */
  stepId?: string;
  /** Which pass, on an `iteration` node. */
  iterationIndex?: number;
  status: RunStatus;
  /** Wall-clock for a step; the sum of the subtree for a group. */
  durationMs?: number;
  /** `undefined` is *unmeasured* and renders as `—`; `0` is a measured nothing.
   *  A pre-S2 run has neither count, and must render degraded, not broken. */
  itemsIn?: number;
  itemsOut?: number;
  /** The per-port split of `itemsOut` — what lets a branch say "2 went true,
   *  3 went false" rather than having the UI infer it. */
  ports?: Record<string, number>;
  /** The step's error bag, verbatim. Open-shaped: the worker may start writing
   *  a key without a client release. */
  error?: Record<string, unknown>;
  /** The step's output document ref, for the detail pane's lazy fetch. */
  outputRef?: string;
  children?: RunNode[];
}

/**
 * One segment of a path, parsed.
 *
 * The loop separator is a colon *inside* a segment, never a dot: nesting depth
 * counts dots (`MAX_NESTING_DEPTH`), so a 500-pass loop has to charge exactly
 * one level. That makes `batch:3` one segment naming a pass, not two levels.
 */
interface Segment {
  /** The node id, with any pass index stripped. */
  nodeId: string;
  /** The pass index, when this segment is a loop pass. */
  iteration?: number;
}

export function parseSegment(raw: string): Segment {
  const cut = raw.lastIndexOf(RUN_STEP_PASS_SEP);
  if (cut <= 0) return { nodeId: raw };
  const iteration = Number(raw.slice(cut + 1));
  // A colon that is not followed by a plain integer is part of the node's own
  // name, not a pass marker. `graph.py`'s `_LOOP_ID_RE` forbids `:` in a loop
  // id so the engine can never produce an ambiguous one, but a hand-written or
  // imported flow is not bound by that, and mis-reading a name as a pass index
  // would silently invent an iteration that never ran.
  if (!Number.isInteger(iteration) || iteration < 0) return { nodeId: raw };
  return { nodeId: raw.slice(0, cut), iteration };
}

export function parsePath(path: string): Segment[] {
  return path.split(RUN_STEP_PATH_SEP).map(parseSegment);
}

/**
 * Rollup precedence: the worst thing anywhere in a subtree is what its ancestor
 * rows report. A failure buried three levels inside a sub-flow has to be
 * visible at the run root **without expanding anything** — that is the whole
 * reason the tree beats the flat list it replaces.
 *
 * `running` outranks `skipped` and `succeeded` but not `failed`: a group that is
 * still going has not finished failing, but one that already failed is not
 * "still working" in any sense a person cares about.
 */
const STATUS_RANK: Record<string, number> = {
  failed: 4,
  running: 3,
  skipped: 2,
  succeeded: 1,
  stale: 1,
  idle: 0,
};

export function worstStatus(statuses: readonly RunStatus[]): RunStatus {
  return statuses.reduce<RunStatus>(
    (worst, status) => ((STATUS_RANK[status] ?? 0) > (STATUS_RANK[worst] ?? 0) ? status : worst),
    'idle',
  );
}

/** The wire's `status` string, narrowed. Anything unrecognised reads as `idle`
 *  rather than throwing: a status this build has not heard of is a reason to
 *  render a row plainly, never a reason to lose the whole tree. */
function toRunStatus(raw: string): RunStatus {
  return raw in STATUS_RANK && raw !== 'stale' ? (raw as RunStatus) : 'idle';
}

/** Sum of defined values, or `undefined` when nothing was measured. Keeps the
 *  `—` / `0` distinction intact through a rollup: a group whose children all
 *  predate S2 must not report `0`. */
function sumDefined(values: readonly (number | undefined)[]): number | undefined {
  const known = values.filter((value): value is number => value !== undefined);
  return known.length === 0 ? undefined : known.reduce((total, value) => total + value, 0);
}

/** A mutable node under construction, before children are ordered and rolled
 *  up. `order` is the smallest `step_index` seen beneath it, which is what puts
 *  a group where its first step ran. */
interface Building {
  node: RunNode;
  order: number;
  children: Map<string, Building>;
}

function makeBuilding(node: RunNode, order: number): Building {
  return { node, order, children: new Map() };
}

/**
 * Build the tree for a run.
 *
 * `flow` is the definition currently open on the canvas, and it is used for
 * exactly one thing: deciding whether a row maps to a node the user can see.
 * A step's `stepId` is set only when its path is a single segment *and* that id
 * is in this flow — so the tree of a sub-flow's run, viewed from the parent,
 * never claims a canvas node it does not have.
 */
export function buildRunTree(
  steps: readonly StepOut[],
  flow: Pick<FlowDefinition, 'nodes'>,
  options: { runLabel?: string } = {},
): RunNode {
  const canvasNodes = new Set(flow.nodes.map((node) => node.id));
  const root = makeBuilding(
    {
      id: '',
      kind: 'run',
      label: options.runLabel ?? 'Run',
      path: '',
      status: 'idle',
    },
    Number.MAX_SAFE_INTEGER,
  );

  for (const step of steps) {
    if (step.node_id === null) continue; // a row with no coordinates cannot be placed
    placeStep(root, step, canvasNodes);
  }

  return finalize(root).node;
}

/**
 * Walk a step's path from the root, creating the ancestors it implies, and fill
 * the leaf in from the row itself.
 *
 * A node can be reached twice — once as somebody's ancestor, once by its own
 * row — and in either order, because a sub-flow's invoking step writes its row
 * *after* the steps inside it. So `kind` is **promoted, never demoted**: a node
 * that has passes under it is a `loop` and a node that has steps under it is a
 * `subrun`, whichever visit got there first. Downgrading a group back to `step`
 * when its own row finally lands is how a sub-flow would lose its children's
 * badge halfway through a run.
 */
function placeStep(root: Building, step: StepOut, canvasNodes: ReadonlySet<string>): void {
  const segments = parsePath(step.node_id as string);
  let parent = root;
  let prefix = '';

  segments.forEach((segment, depth) => {
    const last = depth === segments.length - 1;
    const isPass = segment.iteration !== undefined;
    // Only a top-level node is a node of *this* canvas. One inside a sub-flow
    // is not, and must never be selectable as though it were (A5).
    const stepId = depth === 0 && canvasNodes.has(segment.nodeId) ? segment.nodeId : undefined;

    if (isPass) {
      // A loop pass is two nodes, not one: the loop that owns every pass, and
      // the pass itself. Splitting them is what lets 400 passes collapse behind
      // one row instead of flooding the parent with 400 siblings.
      const loopKey = prefix + segment.nodeId;
      parent = ensureChild(parent, loopKey, step.step_index, 'loop', () => ({
        id: loopKey,
        kind: 'loop',
        label: segment.nodeId,
        path: loopKey,
        stepId,
        status: 'idle',
      }));
      const passKey = `${loopKey}${RUN_STEP_PASS_SEP}${segment.iteration}`;
      parent = ensureChild(parent, passKey, step.step_index, 'iteration', () => ({
        id: passKey,
        kind: 'iteration',
        // One-based, because "Pass 1" is what a person counts. The zero-based
        // index stays on `iterationIndex` for anything matching the wire.
        label: `Pass ${(segment.iteration as number) + 1}`,
        path: passKey,
        iterationIndex: segment.iteration,
        status: 'idle',
      }));
      prefix = `${passKey}${RUN_STEP_PATH_SEP}`;
    } else {
      const selfKey = prefix + segment.nodeId;
      parent = ensureChild(parent, selfKey, step.step_index, last ? 'step' : 'subrun', () => ({
        id: selfKey,
        kind: last ? 'step' : 'subrun',
        label: segment.nodeId,
        path: selfKey,
        stepId,
        status: 'idle',
      }));
      prefix = `${selfKey}${RUN_STEP_PATH_SEP}`;
    }

    if (last) fillFromStep(parent.node, step);
  });
}

/** How strongly a kind describes a node. A visit may raise a node's kind but
 *  never lower it — see `placeStep`. `iteration` is its own peak: a pass is
 *  only ever reached as a pass. */
const KIND_RANK: Record<RunNodeKind, number> = {
  run: 4,
  loop: 3,
  iteration: 3,
  subrun: 2,
  step: 1,
};

function ensureChild(
  parent: Building,
  key: string,
  order: number,
  kind: RunNodeKind,
  create: () => RunNode,
): Building {
  const existing = parent.children.get(key);
  if (existing) {
    // A group's position is its *earliest* child's, so a sub-flow sits where it
    // started rather than where its invoking step's row happened to land.
    existing.order = Math.min(existing.order, order);
    if (KIND_RANK[kind] > KIND_RANK[existing.node.kind]) existing.node.kind = kind;
    return existing;
  }
  const made = makeBuilding(create(), order);
  parent.children.set(key, made);
  return made;
}

/** Copy a row's own measurements onto its node. Only the fields the row
 *  actually carries — an absent count stays absent, so the rollup below can
 *  still tell "unmeasured" from "zero". */
function fillFromStep(node: RunNode, step: StepOut): void {
  node.status = toRunStatus(step.status);
  if (step.duration_ms !== null) node.durationMs = step.duration_ms;
  if (step.items_in !== null) node.itemsIn = step.items_in;
  if (step.items_out !== null) node.itemsOut = step.items_out;
  if (step.ports !== null) node.ports = step.ports;
  if (step.error !== null) node.error = step.error;
  if (step.output_ref !== null) node.outputRef = step.output_ref;
}

/**
 * Order the children by when they ran and roll the subtree up into its parent.
 *
 * Order is `step_index`, never wall-clock and never a sort the user picked: the
 * tree's order *is* execution order, and re-sorting it destroys the nesting
 * that is the point of drawing it.
 */
function finalize(building: Building): Building {
  const children = [...building.children.values()]
    .sort((a, b) => a.order - b.order)
    .map(finalize);
  if (children.length === 0) return building;

  building.node.children = children.map((child) => child.node);
  const statuses = children.map((child) => child.node.status);
  // A group row shows the worst of itself and everything under it. A sub-flow's
  // invoking step succeeds when the sub-flow does, so without the rollup a
  // failure inside it would be invisible until someone expanded the row —
  // which is the flat list's failure, reproduced with indentation.
  building.node.status = worstStatus([building.node.status, ...statuses]);
  if (building.node.durationMs === undefined) {
    building.node.durationMs = sumDefined(children.map((child) => child.node.durationMs));
  }
  // Counts roll up only where the group has none of its own. A sub-flow's
  // invoking step reports what it handed back to *this* flow, which is the
  // honest number for that row — summing its children would count the items
  // that moved between the child flow's steps as though they had all arrived
  // here.
  if (building.node.itemsIn === undefined && building.node.itemsOut === undefined) {
    building.node.itemsIn = sumDefined(children.map((child) => child.node.itemsIn));
    building.node.itemsOut = sumDefined(children.map((child) => child.node.itemsOut));
  }
  return building;
}

/** Depth-first, parents before children — the order the rows are drawn in, and
 *  the order keyboard traversal moves through. */
export function flattenTree(
  root: RunNode,
  isExpanded: (node: RunNode) => boolean,
): { node: RunNode; level: number }[] {
  const rows: { node: RunNode; level: number }[] = [];
  const walk = (node: RunNode, level: number): void => {
    rows.push({ node, level });
    if (node.children && isExpanded(node)) {
      for (const child of node.children) walk(child, level + 1);
    }
  };
  walk(root, 0);
  return rows;
}

/**
 * The deepest failing node, for **Jump to failure** and for auto-expand.
 *
 * Deepest, not first: a failed sub-flow row and the step inside it that
 * actually threw are both `failed`, and landing on the parent tells the user
 * only what they already knew from the root.
 */
export function deepestFailure(root: RunNode): RunNode | undefined {
  if (root.status !== 'failed') return undefined;
  const failedChild = root.children?.find((child) => child.status === 'failed');
  return failedChild ? (deepestFailure(failedChild) ?? failedChild) : root;
}

/**
 * Every ancestor id of a node, root first — what has to be expanded to reveal
 * it, for auto-expand-to-failure and for revealing a canvas selection's row.
 *
 * A loop pass contributes **two** ancestors, not one (`batch` then `batch:3`),
 * because the tree splits the loop from its passes. Slicing the path on dots
 * alone would skip the loop row and leave the pass hidden under a collapsed
 * parent — the bug this function exists to not have.
 */
export function ancestorIds(path: string): string[] {
  const ids: string[] = [''];
  let prefix = '';
  const segments = parsePath(path);
  segments.forEach((segment, depth) => {
    const last = depth === segments.length - 1;
    const nodeKey = prefix + segment.nodeId;
    if (!last) ids.push(nodeKey);
    if (segment.iteration !== undefined) {
      // The loop is an ancestor of the pass even when the pass is the target.
      if (last) ids.push(nodeKey);
      const passKey = `${nodeKey}${RUN_STEP_PASS_SEP}${segment.iteration}`;
      if (!last) ids.push(passKey);
      prefix = `${passKey}${RUN_STEP_PATH_SEP}`;
    } else {
      prefix = `${nodeKey}${RUN_STEP_PATH_SEP}`;
    }
  });
  return ids;
}
