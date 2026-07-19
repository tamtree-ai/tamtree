/**
 * A crew member as a canvas node (Task 2.2) — the `ai_sub` sub-tile look the
 * demo's crew-editor promises, finally live. A member is an editor-side
 * projection of one entry in the lead Agent node's `params.members` (IC1), not
 * a flow node: it carries no ports of its own beyond the single target handle
 * where the lead's "delegates to" edge lands, and it is never serialized.
 */

import { Handle, Position, type NodeProps } from '@xyflow/react';
import { memo } from 'react';

import { cn } from '../lib/utils';
import { MEMBER_TARGET_HANDLE, type MemberCanvasNode } from './convert';
import { KIND_TILE } from './tiles';

const tile = KIND_TILE.ai_sub;

/** A tools/skills count chip; hidden at zero so a bare member stays clean. */
function CountChip({ count, label }: { count: number; label: string }) {
  if (count <= 0) return null;
  return (
    <span className="rounded-full bg-neutral-soft px-1.5 py-0.5 text-[10px] font-semibold text-ink-2">
      {count} {count === 1 ? label : `${label}s`}
    </span>
  );
}

export const MemberNode = memo(function MemberNode({ data, selected }: NodeProps<MemberCanvasNode>) {
  const { name, description, toolCount, skillCount } = data.member;

  return (
    <div
      className={cn(
        'relative w-[180px] rounded-[12px] border-[1.5px] border-hairline-2 bg-surface text-[12.5px] shadow-card',
        selected && 'border-brand shadow-card-lg ring-[3px] ring-brand-soft-2',
      )}
    >
      <Handle
        id={MEMBER_TARGET_HANDLE}
        type="target"
        position={Position.Left}
        style={{
          width: 10,
          height: 10,
          background: 'var(--surface)',
          border: '2px solid var(--hairline-2)',
        }}
      />
      <div className="flex items-center gap-2 px-[11px] py-[9px]">
        <span
          aria-hidden
          className={cn(
            'flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-[7px] text-[13px]',
            tile.className,
          )}
        >
          {tile.glyph}
        </span>
        <span className="min-w-0">
          <span className="block truncate leading-[1.25] font-[650] text-ink">
            {name || 'Unnamed member'}
          </span>
          <span className="block text-[11px] text-ink-3">Crew member</span>
        </span>
      </div>
      {description && (
        <div className="border-t border-hairline px-[11px] py-[6px] text-[11px] leading-[1.35] text-ink-2">
          <span className="line-clamp-2">{description}</span>
        </div>
      )}
      {(toolCount > 0 || skillCount > 0) && (
        <div className="flex flex-wrap items-center gap-1.5 border-t border-hairline px-[11px] py-[7px]">
          <CountChip count={toolCount} label="tool" />
          <CountChip count={skillCount} label="skill" />
        </div>
      )}
    </div>
  );
});
