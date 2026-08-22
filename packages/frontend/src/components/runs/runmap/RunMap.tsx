/**
 * §4.2 — **the run map**: the workflow, drawn as its author drew it, with what
 * the run did painted onto it.
 *
 * The design calls this "the single highest-value addition for a non-technical
 * reader", and the reason is in its own example: a failed run reads *green,
 * green, green, red `0 items`, two greyed cards* — the diagnosis is available
 * before a word has been read. The tree below answers *what happened in what
 * order*; this answers *where in the workflow*, which is the question somebody
 * who did not write the workflow actually arrives with.
 *
 * **Read-only React Flow, and no layout pass** (§8.4). The gate on this phase
 * was that the prototype's flexbox strip cannot draw a branch, and the answer
 * §8.4 reached for was to reuse the editor's React Flow layout rather than
 * reimplement one. It turns out there is nothing to reuse and nothing to
 * compute: a published version's definition stores every node's `position`, so
 * the map draws the arrangement the author made. Branches, parallel ports and
 * a loop wired back on itself all come out right because they were right on the
 * canvas.
 *
 * **It does not take the wheel.** `zoomOnScroll` is off and `preventScrolling`
 * is off, so scrolling over the map scrolls the page — a panel that swallows
 * the wheel is the same broken promise `RunWorkspace` was built to keep, in a
 * different form. Dragging pans, and `fitView` means the common case needs
 * neither.
 *
 * Nothing here is editable: no dragging nodes, no connecting, no deleting. This
 * is a picture of something that already happened.
 */

import { Background, Controls, ReactFlow, type Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useEffect, useMemo, useState } from 'react';

import { RunMapNode, type RunMapFlowNode } from './RunMapNode';
import { runMapCards, runMapLinks, type RunMapInput, type RunMapLink } from './run-map';

const NODE_TYPES = { runMapCard: RunMapNode };

/**
 * Below this the map is a keyhole, and the timeline is the view that fits.
 *
 * A branching run needs two `NODE_SLOT_W` columns side by side with a
 * connector label between them — call it 700px of workspace, which after the
 * shell's 232px rail and the page's 64px frame is about 1000px of window. 900
 * is the same threshold read a little generously, because `fitView` will shrink
 * to fit and a slightly tight map still beats no map.
 *
 * A **viewport** query rather than a container query, unlike `workspace-layout`
 * — and the difference is real: that one chooses how to lay a component out,
 * which is CSS's job, and this one chooses which component to mount, which is
 * not. Rendering both and hiding one would mount React Flow on a phone to show
 * nobody anything.
 */
export const MAP_NEEDS_PX = 900;

export function useMapFits(): boolean {
  const [fits, setFits] = useState(
    () => typeof window === 'undefined' || (window.matchMedia?.(`(min-width: ${MAP_NEEDS_PX}px)`)?.matches ?? true),
  );
  useEffect(() => {
    const query = window.matchMedia?.(`(min-width: ${MAP_NEEDS_PX}px)`);
    if (!query) return;
    const onChange = () => setFits(query.matches);
    query.addEventListener('change', onChange);
    return () => query.removeEventListener('change', onChange);
  }, []);
  return fits;
}

/** The line's colour per state, from the same tokens the canvas's edges use.
 *  `skipped` is the one worth looking at twice: a decision the flow made is not
 *  a failure, so it is drawn quiet rather than red — the `0 items` on it is
 *  what says what happened. */
const LINK_STROKE: Record<RunMapLink['state'], string> = {
  hot: 'var(--running)',
  taken: 'var(--good)',
  done: 'var(--good)',
  skipped: 'var(--line-2)',
  blocked: 'var(--line-2)',
  idle: 'var(--line-2)',
};

const LABEL_INK: Record<RunMapLink['tone'], string> = {
  taken: 'var(--ink-2)',
  empty: 'var(--danger-ink)',
  pending: 'var(--ink-3)',
};

export interface RunMapProps extends RunMapInput {
  /** Whether the run has ended — `cardStateWord` needs it to tell *Queued* from
   *  *Didn't run*, which is the same absence read at two different times. */
  runFinished: boolean;
  /** The step the workspace below is showing, so the two agree about what is
   *  being read. */
  selectedId?: string | null;
  onSelect: (nodeId: string) => void;
  className?: string;
}

export function RunMap({ runFinished, selectedId, onSelect, className, ...input }: RunMapProps) {
  const nodes = useMemo<RunMapFlowNode[]>(
    () =>
      runMapCards(input).map((card) => ({
        id: card.id,
        type: 'runMapCard' as const,
        position: card.position,
        data: { card, runFinished, selected: card.id === selectedId, onSelect },
        draggable: false,
        connectable: false,
        // React Flow's own selection is not this map's: the page has exactly
        // one selected step and the workspace owns it.
        selectable: false,
      })),
    /* The fields, not `input`: it is a rest-spread of props and so a new object
       every render, which would make this memo do nothing at all. Each field
       here is one `runMapCards` reads. */
    [input.definition, input.graph, input.passes, input.durations, input.manifestOf, input.nameOf, runFinished, selectedId, onSelect],
  );

  const edges = useMemo<Edge[]>(
    () =>
      runMapLinks(input).map((link) => ({
        id: link.id,
        source: link.source,
        target: link.target,
        // The port name rides with the count, because a reader asking "which
        // way did it go" and one asking "how much went" are asking once.
        label: link.port ? `${link.port} · ${link.label}` : link.label,
        animated: link.state === 'hot',
        style: { stroke: LINK_STROKE[link.state], strokeWidth: 1.5 },
        labelStyle: { fill: LABEL_INK[link.tone], fontSize: 11, fontWeight: 600 },
        labelBgStyle: { fill: 'var(--surface)' },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 4,
      })),
    // Likewise — and `runMapLinks` reads only these two.
    [input.definition, input.graph],
  );

  return (
    <div className={className}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView
        fitViewOptions={{ padding: 0.15, maxZoom: 1 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        edgesFocusable={false}
        zoomOnScroll={false}
        zoomOnDoubleClick={false}
        preventScrolling={false}
        panOnScroll={false}
        minZoom={0.2}
        maxZoom={1.5}
        aria-label="The run, start to finish"
      >
        <Background gap={16} />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}
