/**
 * One card on the run map — a **real `<button>`** (§6), which is most of what
 * makes this different from the canvas tile it borrows its colours from.
 *
 * The canvas draws a 60px squircle with the name below it, because on a canvas
 * the picture is the subject and the name is a caption. Here the reader is
 * usually not the person who drew the workflow, and often not a person who
 * would call it a workflow: the name is the subject, the glyph is the caption,
 * and the state is spelled out in words beside them (§4.4 — status is never
 * colour alone, and "amber" is not a status anyone can name).
 *
 * **The colour and the glyph are `tileFor` and `NodeIcon`, always** (F3). A run
 * surface that draws its own picture of a node type forks the vocabulary the
 * editor spent a phase making consistent, and the fork is invisible until
 * somebody puts the two windows side by side.
 *
 * The handles are anchors, not ports. A map has one line into a card and one
 * out of it whatever the flow's ports are — which branch a line left by is
 * carried on the line's own label (`rejected · 0 items`), where a reader can
 * read it, rather than by which pixel it starts from.
 */

import { Handle, Position, type NodeProps, type Node } from '@xyflow/react';

import { cn } from '../../../lib/utils';
import { NodeIcon } from '../../../editor/node-icons';
import { tileFor, tileStyle } from '../../../editor/tiles';
import type { RunMapCard } from './run-map';
import { cardStateWord } from './run-map';

export interface RunMapNodeData extends Record<string, unknown> {
  card: RunMapCard;
  runFinished: boolean;
  selected: boolean;
  onSelect: (nodeId: string) => void;
}

export type RunMapFlowNode = Node<RunMapNodeData, 'runMapCard'>;

/** Border and text weight per state. Colour carries the state and the word
 *  beside it carries the same fact, so neither is load-bearing alone. */
const STATE_RING: Record<RunMapCard['state'], string> = {
  running: 'border-running text-running-ink',
  waiting: 'border-warn text-warn-ink',
  failed: 'border-danger text-danger-ink',
  succeeded: 'border-good text-good-ink',
  skipped: 'border-line-2 text-ink-3',
  queued: 'border-line-2 text-ink-3',
  idle: 'border-line-2 text-ink-3',
};

/** A step the run went around, or never reached, is **dimmed rather than
 *  hidden** (§4.2): the shape of the whole workflow is the thing the map is
 *  for, and a run that took one of two branches is only legible if the other
 *  branch is on screen to have not been taken. */
const FADED = new Set<RunMapCard['state']>(['skipped', 'idle', 'queued']);

export function RunMapNode({ data }: NodeProps<RunMapFlowNode>) {
  const { card, runFinished, selected, onSelect } = data;
  const word = cardStateWord(card.state, runFinished);

  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} className="!opacity-0" />
      <button
        type="button"
        onClick={() => onSelect(card.id)}
        aria-current={selected ? 'true' : undefined}
        /* Both, and they say the same thing. The visible text is a name over a
           state, which a screen reader would otherwise read as two fragments
           run together; the label makes it the sentence a sighted reader
           assembles from the layout. The `title` is the mouse's version of the
           same (§6). */
        aria-label={`${card.name} — ${word}`}
        title={`${card.name} — ${word}`}
        className={cn(
          /* `pointer-events-auto` is not decoration. With dragging, connecting
             and selection all off, React Flow marks the node wrapper
             `pointer-events: none` and its pane takes every click — so the
             card was visible, focusable by keyboard, and unclickable by mouse.
             `nopan` stops a press on the card panning the map underneath it. */
          'nopan pointer-events-auto',
          'flex w-[168px] items-center gap-2 rounded border bg-surface px-2.5 py-2 text-left',
          'hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus',
          STATE_RING[card.state],
          FADED.has(card.state) && 'opacity-60',
          selected && 'ring-2 ring-focus',
        )}
      >
        <span
          aria-hidden
          className="grid size-8 shrink-0 place-items-center rounded-btn border border-line"
          style={card.manifest ? tileStyle(tileFor(card.manifest)) : undefined}
        >
          <NodeIcon type={card.type} manifest={card.manifest} size={18} />
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="truncate text-xs font-[650] text-ink">{card.name}</span>
          {/* `text-xs`, the same step the tree's second line uses. D7's scale
              is six steps and the conformance suite keeps it that way — the
              name and the state are told apart by weight and ink, which is how
              the tree tells them apart too. */}
          <span className="truncate text-xs leading-tight">
            {word}
            {/* §4.2's `3 passes`. On the card rather than in the tree, because
                the tree already draws each pass as a row — what the map adds is
                how many there were without opening anything. */}
            {card.passes !== undefined && ` · ${card.passes} pass${card.passes === 1 ? '' : 'es'}`}
          </span>
        </span>
      </button>
      <Handle type="source" position={Position.Right} isConnectable={false} className="!opacity-0" />
    </>
  );
}
