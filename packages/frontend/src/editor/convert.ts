/**
 * Graph ↔ flow conversion (P2.8 unit-test target). The canvas edits React
 * Flow nodes/edges; saving converts back to the canonical §17.10
 * FlowDefinition with `nodes_in_order` computed here at save time by
 * topological sort over data edges — never derived at run time (§6.3).
 */

import type { Edge, Node } from '@xyflow/react';

import { isProjectedId } from './projection-ids';

import type { TriggerHealth } from '../lib/flows';
import { CREW_LEAD_TYPES } from './flow-lint';
import type { LastRunTelemetry } from './last-run';
import {
  DELEGATE_EDGE_LABEL,
  projectMembers,
  type SyntheticMemberNode,
} from './members-projection';
import type {
  Connection,
  FlowDefinition,
  NodeInstance,
  NodeManifest,
  PinnedData,
  RunStatus,
} from './types';
import { DEFAULT_NODE_SETTINGS } from './types';
import type { TileRunState } from './run-graph';

export interface TamtreeNodeData {
  instance: NodeInstance;
  manifest: NodeManifest | undefined;
  /** What the *wire* said about this step — the live SSE stream's own word.
   *  Owns everything strictly about a step in flight: the elapsed ticker, the
   *  failure text, the link to the trace. */
  runStatus: RunStatus;
  /** E1: what the *graph* concluded, which is a superset — it adds `queued`
   *  and `skipped`, neither of which any single step can report about itself
   *  (`run-graph.ts`). This is what the tile draws. Two fields rather than one
   *  because they answer different questions and only one of them survives a
   *  reload: `runStatus` needs a live stream, `runState` is derived from the
   *  run's own rows. Undefined on a synthetic node, where the tile falls back
   *  to `runStatus`. */
  runState?: TileRunState;
  /** This step's output is pinned (P3.4): test runs reuse the pinned items. */
  pinned?: boolean;
  /** P12.2 TR10e: this trigger's registration health, once the flow is active.
   *  Undefined on every non-trigger node and on unregistered triggers. */
  health?: TriggerHealth;
  /** Task 1.2: a crew lint problem anchored to this node (dead step, second
   *  lead, trigger-in-crew), shown as a warning chip. Undefined when clean. */
  lintMessage?: string;
  /** Why this step failed, as the worker reported it (`run_failed`'s `message`,
   *  matched on its `node_id`). Rendered on the canvas beside the failed tile
   *  rather than in a tooltip — a red tile that won't say what went wrong is
   *  the worst version of an error state. Undefined unless this node is the
   *  one the worker blamed. */
  runError?: string;
  /** The run the status came from, so the failure chip can link to its trace.
   *  Undefined outside a run. */
  runId?: string;
  /** W2: when this session's own run started *this* step (`Date.now()` at
   *  `step_start`), so the tile can tick an elapsed pill while it runs.
   *  Undefined outside a run; null once the step is no longer running — see
   *  `NodeRunState.startedAt`. */
  startedAt?: number | null;
  /** A7: the SSE stream carrying this run has been down long enough to say so
   *  (`RunProgress.connection`). The tile keeps its last known state — that is
   *  the honest thing to do with no news — but stops *animating* it: a pulsing
   *  border and a ticking elapsed pill are both claims about right now, and
   *  neither is true once the stream is gone. */
  runStale?: boolean;
  /** C5: the inspector's "Run from here" is hovered and this step is **not** in
   *  the scope that run would touch. The dim is the count in the footer drawn
   *  on the graph — the count says how many, this says which. Undefined (not
   *  `false`) when nothing is hovered, so the common case adds no node data. */
  outOfScope?: boolean;
  /** B1: what a *pending composer proposal* would do to this step — or, for
   *  `applied`, what the turn the user just approved did to it. Undefined (not
   *  a `'none'` member) when there is no proposal, so the common case adds no
   *  node data.
   *
   *  `added` is a **ghost**: that tile is drawn from the proposed definition
   *  and is not in the canvas's node state at all, so it cannot be dragged,
   *  selected, deleted or saved. The other three mark a tile that is really
   *  there. */
  proposed?: 'added' | 'edited' | 'removed' | 'applied';
  /** T2.9: this step runs a child flow that can be expanded in place. The tile
   *  draws a visible Expand/Collapse pill from it — the canvas owns expansion
   *  state, so the tile is told rather than asked. Undefined on every step
   *  that is not a resolvable child-flow step. */
  /** D2: this step runs a child flow that has been edited in this canvas and not
   *  yet saved. Matters most on a *collapsed* tile, where the edits are on
   *  screen nowhere and this is the only evidence they exist. */
  childDirty?: boolean;
  expansion?: {
    readonly expanded: boolean;
    readonly onToggle: () => void;
    /** Why this step will not expand, when it will not. Shown in place of the
     *  frame, because an affordance that does nothing reads as broken. */
    readonly refused?: string;
  };
  /** This step was just spliced into a connection — play the entrance once.
   *  Presentation only; never serialised (only `data.instance` is), so it does
   *  not survive an undo/redo round trip, which is the right answer: restoring
   *  a graph is not the same event as building one. */
  entering?: boolean;
  /** W1: this step's last finished-run telemetry ("ran 2m ago · 180ms ·
   *  $0.002"), history only. Undefined while the flow's runs are still
   *  loading or it has none; the tile itself decides whether to *show* it
   *  (selected/hovered, not collapsed, no live run in this session — see
   *  `TamtreeNode`). */
  lastRun?: LastRunTelemetry | null;
  [key: string]: unknown;
}

export type CanvasNode = Node<TamtreeNodeData, 'tamtree'>;

export function edgeId(connection: Connection): string {
  const { from_node, from_port, to_node, to_port } = connection;
  return `${from_node}.${from_port}->${to_node}.${to_port}`;
}

export function flowToGraph(
  definition: FlowDefinition,
  manifests: Map<string, NodeManifest>,
): { nodes: CanvasNode[]; edges: Edge[] } {
  const nodes: CanvasNode[] = definition.nodes.map((instance) => ({
    id: instance.id,
    type: 'tamtree',
    position: { x: instance.position[0], y: instance.position[1] },
    data: {
      instance,
      manifest: manifests.get(instance.type),
      runStatus: 'idle',
      pinned: Boolean(definition.pinned_data?.[instance.id]?.length),
    },
  }));
  const edges: Edge[] = definition.connections.map((connection) => ({
    id: edgeId(connection),
    // `data` is the registered `DataEdge` (see `EDGE_TYPES`). Tagged here and
    // in `onConnect` so every edge on the canvas has the same renderer —
    // an untagged edge silently falls back to React Flow's default bezier,
    // which is how you end up with two visual languages in one graph.
    type: 'data',
    source: connection.from_node,
    sourceHandle: `out-${connection.from_port}`,
    target: connection.to_node,
    targetHandle: `in-${connection.to_port}`,
  }));
  return { nodes, edges };
}

function handlePort(handle: string | null | undefined, prefix: string): string {
  if (!handle) return 'main';
  return handle.startsWith(prefix) ? handle.slice(prefix.length) : handle;
}

export function graphToConnections(edges: Edge[]): Connection[] {
  return edges.map((edge) => ({
    from_node: edge.source,
    from_port: handlePort(edge.sourceHandle, 'out-'),
    to_node: edge.target,
    to_port: handlePort(edge.targetHandle, 'in-'),
  }));
}

const DATA_PORT_PREFIX_TYPES = new Set(['main', 'error']);

function isDataEdge(
  connection: Connection,
  nodesById: Map<string, CanvasNode>,
): boolean {
  const source = nodesById.get(connection.from_node);
  const spec = source?.data.manifest?.outputs.find((port) => port.name === connection.from_port);
  return spec === undefined || DATA_PORT_PREFIX_TYPES.has(spec.type);
}

/**
 * Deterministic Kahn's over data edges, ties broken by the previous stored
 * order then node id — the same definition always serializes identically.
 * Throws on cycles (the canvas rejects them before save).
 */
export function computeNodesInOrder(
  nodes: CanvasNode[],
  edges: Edge[],
  previousOrder: string[] = [],
): string[] {
  const nodesById = new Map(nodes.map((node) => [node.id, node]));
  const rank = new Map(previousOrder.map((id, index) => [id, index]));
  const byStableOrder = (a: string, b: string) =>
    (rank.get(a) ?? Number.MAX_SAFE_INTEGER) - (rank.get(b) ?? Number.MAX_SAFE_INTEGER) ||
    a.localeCompare(b);

  const indegree = new Map<string, number>(nodes.map((node) => [node.id, 0]));
  const outgoing = new Map<string, string[]>(nodes.map((node) => [node.id, []]));
  for (const connection of graphToConnections(edges)) {
    if (!nodesById.has(connection.from_node) || !nodesById.has(connection.to_node)) continue;
    if (!isDataEdge(connection, nodesById)) continue;
    outgoing.get(connection.from_node)?.push(connection.to_node);
    indegree.set(connection.to_node, (indegree.get(connection.to_node) ?? 0) + 1);
  }

  const order: string[] = [];
  const remaining = nodes.map((node) => node.id).sort(byStableOrder);
  while (remaining.length > 0) {
    const readyIndex = remaining.findIndex((id) => (indegree.get(id) ?? 0) === 0);
    if (readyIndex === -1) {
      throw new Error(`cycle through main ports involving nodes ${remaining.sort().join(', ')}`);
    }
    const [ready] = remaining.splice(readyIndex, 1);
    order.push(ready);
    for (const successor of outgoing.get(ready) ?? []) {
      indegree.set(successor, (indegree.get(successor) ?? 0) - 1);
    }
  }
  return order;
}

export function graphToFlow(
  nodes: CanvasNode[],
  edges: Edge[],
  previous: FlowDefinition,
  pinnedData?: PinnedData,
  // R3-F-001 belt-and-braces: a graph edit bug (or any future one shaped like
  // it) can leave an edge pointing at a node that isn't on the canvas. That
  // used to reach the server as a connection to an unknown node, failing Save
  // outright. Dropping it here instead turns a hard failure into a recoverable
  // one; `onDroppedConnections` lets the caller surface what was dropped
  // rather than losing it silently.
  onDroppedConnections?: (dropped: Connection[]) => void,
): FlowDefinition {
  // IC1 guard: synthetic crew-member and sub-workflow nodes/edges are an
  // editor-side projection
  // and must never reach `definition.nodes`. The canvas merges them only into
  // the React Flow display graph, so in practice they don't arrive here — but
  // stripping them unconditionally makes the invariant hold no matter how a
  // caller wires the merge, and pins it with a test.
  nodes = nodes.filter((node) => !isProjectedId(node.id));
  edges = edges.filter((edge) => !isProjectedId(edge.id) && !isProjectedId(edge.target));
  const nodeIds = new Set(nodes.map((node) => node.id));
  const dangling = edges.filter((edge) => !nodeIds.has(edge.source) || !nodeIds.has(edge.target));
  if (dangling.length > 0) {
    edges = edges.filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target));
    onDroppedConnections?.(graphToConnections(dangling));
  }
  // Pins survive graph edits but never outlive their node (P3.4).
  const pins = Object.entries(pinnedData ?? previous.pinned_data ?? {}).filter(
    ([nodeId, items]) => nodeIds.has(nodeId) && items.length > 0,
  );
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: previous.flow_type,
    nodes: nodes.map((node) => ({
      ...node.data.instance,
      position: [node.position.x, node.position.y],
    })),
    connections: graphToConnections(edges),
    nodes_in_order: computeNodesInOrder(nodes, edges, previous.nodes_in_order),
    ...(pins.length > 0 ? { pinned_data: Object.fromEntries(pins) } : {}),
    ...(previous.settings ? { settings: previous.settings } : {}),
    // Flow-level state the canvas does not own, carried forward explicitly:
    // this function rebuilds the definition from the graph, so anything not
    // named here is deleted by the next node drag.
    ...(previous.variables ? { variables: previous.variables } : {}),
  };
}

export const MEMBER_NODE_TYPE = 'member';

/** The MemberNode's target handle id — where the lead's "delegates to" edge
 *  lands (shared between the node component and the edge builder). */
export const MEMBER_TARGET_HANDLE = 'member-in';

/** First-paint dimensions for a synthetic member node. React Flow v12 hides a
 *  node until it has dimensions, and it can't retain the *measured* size of our
 *  re-projected (fresh-reference, unmeasured) nodes across renders — so without
 *  these they'd stay `visibility:hidden` forever (the CP-CC2 defect). The width
 *  matches the fixed `MemberNode` tile (`w-[180px]`); the height is a header-only
 *  estimate used only for the very first frame — once the ResizeObserver reports
 *  a real size it's fed back as `measured` (see `member-dims.ts`) and the tile
 *  sizes to its content. */
export const MEMBER_NODE_INITIAL_WIDTH = 180;
export const MEMBER_NODE_INITIAL_HEIGHT = 48;

/** Data on a synthetic crew-member node. Carries the whole `SyntheticMemberNode`
 *  (name/description/counts + the opaque source-of-truth `member` object and its
 *  `agentNodeId`), so the member inspector can commit an edit back to the right
 *  Agent node. */
export interface MemberNodeData {
  member: SyntheticMemberNode;
  [key: string]: unknown;
}

export type MemberCanvasNode = Node<MemberNodeData, typeof MEMBER_NODE_TYPE>;

/** The lead Agent node of a crew graph (the first real node whose type is a
 *  crew lead), or null when the crew has none yet. */
export function crewLeadCanvasNode(
  nodes: CanvasNode[],
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): CanvasNode | null {
  return nodes.find((node) => leadTypes.has(node.data.instance.type)) ?? null;
}

/**
 * The crew-member projection as React Flow nodes + "delegates to" edges, ready
 * to merge into the display graph. Empty for pipelines and for a crew with no
 * lead — so pipeline canvases get **zero** synthetic nodes (IC3). Derived from
 * the live canvas nodes (not the mount definition) so member edits reflect
 * immediately. These are display-only: they never enter the persisted `nodes`
 * state, and `graphToFlow` strips them anyway (IC1).
 */
export function crewMemberGraph(
  flowType: FlowDefinition['flow_type'],
  nodes: CanvasNode[],
  leadTypes: ReadonlySet<string> = CREW_LEAD_TYPES,
): { nodes: MemberCanvasNode[]; edges: Edge[] } {
  if (flowType !== 'crew') return { nodes: [], edges: [] };
  const lead = crewLeadCanvasNode(nodes, leadTypes);
  if (!lead) return { nodes: [], edges: [] };

  const { memberNodes, delegateEdges } = projectMembers(lead.data.instance);
  return {
    nodes: memberNodes.map((member) => ({
      id: member.id,
      type: MEMBER_NODE_TYPE,
      position: member.position,
      data: { member },
      // Removed only through the inspector's confirm flow, never the Delete key
      // (its confirm is destructive); positions are deterministic auto-layout.
      deletable: false,
      draggable: false,
      // Seed dimensions so the node paints on the first frame; the measured size
      // (fed back via member-dims) takes over once the ResizeObserver reports it.
      initialWidth: MEMBER_NODE_INITIAL_WIDTH,
      initialHeight: MEMBER_NODE_INITIAL_HEIGHT,
    })),
    edges: delegateEdges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      // Anchor from the lead's right-side data output to the member's own
      // handle — members fan out to the right, so the edge reads left-to-right.
      sourceHandle: 'out-main',
      targetHandle: MEMBER_TARGET_HANDLE,
      label: DELEGATE_EDGE_LABEL,
      selectable: false,
      deletable: false,
      // Projected from the lead's member list, not from the connection graph:
      // there is no connection here to re-aim.
      reconnectable: false,
      style: { stroke: 'var(--line-2)', strokeWidth: 2 },
      labelStyle: { fill: 'var(--ink-3)', fontSize: 10, fontWeight: 600 },
      labelBgStyle: { fill: 'var(--surface)' },
    })),
  };
}

/** A fresh NodeInstance for a palette drop; ids are stable across edits.
 *
 *  Pure in its arguments — the id is derived from `existingIds`, not from any
 *  module-level counter. React 18 StrictMode (and any other caller that can
 *  run the same inputs twice, e.g. a double-invoked updater) must get back
 *  the *same* id both times, or an edge minted against the first call's id
 *  can end up referencing a node that a second call silently replaced. */
export function newNodeInstance(
  manifest: NodeManifest,
  position: { x: number; y: number },
  existingIds: ReadonlySet<string>,
): NodeInstance {
  const base = manifest.name.split('.').pop() ?? 'node';
  const suffixPattern = new RegExp(`^${base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}_(\\d+)$`);
  let next = 1;
  for (const existingId of existingIds) {
    const match = suffixPattern.exec(existingId);
    if (match) next = Math.max(next, Number(match[1]) + 1);
  }
  const id = `${base}_${next}`;
  const params: Record<string, unknown> = {};
  for (const param of manifest.params) {
    if (param.default !== undefined && param.default !== null) params[param.name] = param.default;
  }
  return {
    id,
    type: manifest.name,
    // Pin what the node was authored against (DP-B/B5, H6): a declarative node
    // is edited as data, so a flow that does not record which version it drew
    // its params from cannot say what changed when the spec is bumped.
    type_version: manifest.version ?? 1,
    params,
    position: [position.x, position.y],
    settings: { ...DEFAULT_NODE_SETTINGS },
    credentials: {},
  };
}
