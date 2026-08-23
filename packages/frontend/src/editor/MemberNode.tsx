/**
 * A crew member as a canvas node — the same species of object as a step.
 *
 * A member is an editor-side projection of one entry in the lead Agent node's
 * `params.members` (IC1), not a flow node: it carries no ports of its own
 * beyond the single target handle where the lead's "delegates to" edge lands,
 * and it is never serialized.
 *
 * ## Why it is a tile now
 *
 * It shipped as a **180px card** — a header row with a 26px chip, a description
 * block behind a divider, and a row of count chips behind another. Three
 * stacked bands of prose sitting in the middle of a canvas of 60px tiles.
 * `TamtreeNode`'s own header calls that shape out by name: a canvas of
 * paragraphs is a canvas you read instead of one you see. The design under
 * review (CF) proposed the same idea at the wrong size — a 72px avatar with the
 * name and a role line beneath — and the *idea* is right: identity in the box,
 * name under it, one quiet line of role. That is `TamtreeNode`'s grammar
 * exactly, so this draws it at `TILE_SIZE` / `TILE_RADIUS` with the shared
 * label stack (`node-label.tsx`) rather than a second set of class lists.
 *
 * What a member does **not** get, and why: no four badge corners (nothing here
 * has a run, a pin or a gate to report), no trailing `+` (a member has no
 * "next" — the lead fans out to all of them at once), and no inline rename (a
 * member's name is a field in its panel, not an id other steps reference).
 *
 * Selection is `TamtreeNode`'s own selected treatment — brand border and ring,
 * **never** a size change — so a selected member and a selected step are one
 * gesture with one result.
 */

import { Handle, Position, type NodeProps } from '@xyflow/react';
import { memo } from 'react';

import { cn } from '../lib/utils';
import { useCanvasActions } from './canvas-actions';
import {
  MEMBER_TARGET_HANDLE,
  type MemberCanvasNode,
  type MemberGhostCanvasNode,
} from './convert';
import {
  NODE_LABEL_MAX_CLASS,
  NODE_NAME_CLASS,
  NodeLabelStack,
  NodeMetaLine,
} from './node-label';
import { MemberIcon } from './node-icons';
import { MEMBER_TILE, TILE_RADIUS, TILE_SIZE, tileStyle } from './tiles';

/* CF5: the member's own colour and its own drawing, both shared with the
   inspector band and the crew catalogue's cards. It was `KIND_TILE.ai_sub` — the
   grey this app paints a node it ships no colour for — and a `◈` that meant
   nothing, on a canvas where the only other thing present is the lead. */
const tile = MEMBER_TILE;
/** A hair under the step tile's 26: `Bot` is a wide drawing (a head and two
 *  antennae) where `Users` is a tall one, and matched by number it reads a size
 *  larger than the lead beside it. */
const ICON_SIZE = 24;

/** The tile box, shared by a member and by the ghost that stands where the
 *  first one will. Only the border differs, which is the whole difference
 *  between "someone is here" and "someone could be". */
const BOX_CLASS =
  'relative flex h-full w-full items-center justify-center text-lg transition-[box-shadow,border-color] duration-short ease-standard';

/**
 * The counts, as one suffix on the meta line rather than as chips.
 *
 * Tried as a corner chip first, the way `TamtreeNode` carries its badges. It
 * does not survive the shrink: a 60px box already holds the kind glyph, and a
 * `2` in its corner is either too small to read or large enough to fight the
 * glyph for the box. On the meta line the same fact costs nothing and reads at
 * every zoom the name does — and unlike a badge it can say *what* it is
 * counting, which "2" in a corner cannot.
 */
function capabilityLine(toolCount: number, skillCount: number): string | null {
  const parts: string[] = [];
  if (toolCount > 0) parts.push(`${toolCount} ${toolCount === 1 ? 'tool' : 'tools'}`);
  if (skillCount > 0) parts.push(`${skillCount} ${skillCount === 1 ? 'skill' : 'skills'}`);
  return parts.length ? parts.join(' · ') : null;
}

export const MemberNode = memo(function MemberNode({ data, selected }: NodeProps<MemberCanvasNode>) {
  const { name, description, toolCount, skillCount } = data.member;
  const counts = capabilityLine(toolCount, skillCount);
  /* One line under the name, chosen by precedence rather than stacked: what
     this member is *for* beats what it is carrying, and a member with both
     keeps the description and folds the counts onto its end. Two independent
     lines would put a 60px tile under three rows of text, which is the card
     this stopped being. */
  const meta = description && counts ? `${description} · ${counts}` : (description || counts);
  const label = name || 'Unnamed member';

  return (
    <div className="group relative" style={{ width: TILE_SIZE, height: TILE_SIZE }}>
      <Handle
        id={MEMBER_TARGET_HANDLE}
        type="target"
        position={Position.Left}
        style={{
          width: 10,
          height: 10,
          background: 'var(--surface)',
          border: '2px solid var(--line-2)',
        }}
      />
      <div
        data-selected={selected || undefined}
        title={description || label}
        className={cn(
          BOX_CLASS,
          'border',
          selected
            ? 'border-brand shadow-[0_0_0_3px_rgba(var(--brand-rgb),.26),0_8px_18px_-10px_rgba(17,24,39,.22)]'
            : '[border-color:color-mix(in_srgb,currentColor_30%,transparent)] hover:shadow-[0_8px_18px_-10px_rgba(17,24,39,.26)]',
        )}
        style={{ borderRadius: TILE_RADIUS, ...tileStyle(tile) }}
      >
        <MemberIcon size={ICON_SIZE} />
      </div>

      <NodeLabelStack>
        <span className={cn(NODE_LABEL_MAX_CLASS, 'truncate')} title={label}>
          <span className={NODE_NAME_CLASS}>{label}</span>
        </span>
        {meta && <NodeMetaLine title={meta}>{meta}</NodeMetaLine>}
      </NodeLabelStack>
    </div>
  );
});

/**
 * The dashed slot where a crew's first member will stand (CF1.4).
 *
 * A crew with a lead and no members is a canvas with one tile on it and no
 * indication that the tile is *supposed* to have people beside it. The ghost
 * says so in the shape of the thing it is asking for, and it stands at the
 * projection's next slot, so the first real member appears exactly where it was.
 *
 * **While `members.length === 0`, and only then.** A permanent "add another"
 * ghost would be a second standing add affordance competing with the pill in
 * the corner, and the pill is the one that generalises — it is the same gesture
 * a pipeline uses.
 *
 * Dashed and quiet for the reason `TamtreeNode`'s `queued`/`skipped` states
 * are: this is an *absence*, and an absence must not take a colour, because a
 * colour would claim something is here.
 */
/* Takes React Flow's node props and reads none of them — the ghost has no
   member behind it. Typed anyway so it can only be registered against a node
   type whose data is empty. */
export const MemberGhostNode = memo(function MemberGhostNode(
  {}: NodeProps<MemberGhostCanvasNode>,
) {
  /* Through the context, not through node data — `canvas-actions.tsx` says
     why: React Flow re-creates `data` on every graph edit, so a callback in
     there either defeats the memo or goes stale. */
  const { onAddCrewMember } = useCanvasActions();
  return (
    <div className="group relative" style={{ width: TILE_SIZE, height: TILE_SIZE }}>
      <Handle
        id={MEMBER_TARGET_HANDLE}
        type="target"
        position={Position.Left}
        style={{ width: 10, height: 10, background: 'var(--surface)', border: '2px solid var(--line-2)' }}
      />
      <button
        type="button"
        aria-label="Add the first member"
        title="Add the first member"
        onClick={(event) => {
          event.stopPropagation();
          onAddCrewMember?.();
        }}
        className={cn(
          BOX_CLASS,
          'nodrag nopan cursor-pointer border-[1.5px] border-dashed border-line-2 text-ink-3',
          'hover:border-brand hover:text-brand-ink',
        )}
        style={{ borderRadius: TILE_RADIUS }}
      >
        <span aria-hidden className="text-xl leading-none">
          +
        </span>
      </button>
      <NodeLabelStack>
        <NodeMetaLine>Add the first member</NodeMetaLine>
      </NodeLabelStack>
    </div>
  );
});
