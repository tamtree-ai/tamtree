/**
 * The flow editor's left panel, after the demo's `.panel.side-left`:
 * searchable step list. Its *contents* are decided by `palette-mode.ts` per
 * flow type (IC5) — this file only renders sections. Pipeline items drag onto
 * the canvas (`application/tamtree-node` carries the manifest name) or add on
 * click; crew items are the lead Agent plus links that attach capabilities on
 * that agent.
 */

import { useMemo, useState, type DragEvent } from 'react';
import { Link } from 'react-router';

import { cn } from '../lib/utils';
import {
  PALETTE_HEADER,
  paletteEntries,
  type PaletteItem,
  type PaletteNodeItem,
} from './palette-mode';
import { KIND_TILE } from './tiles';
import type { FlowDefinition, NodeManifest } from './types';

export const PALETTE_DRAG_TYPE = 'application/tamtree-node';

// Re-exported: `groupByCategory` now lives in the pure `palette-mode` module,
// but callers (and its test) still import it from here.
export { groupByCategory } from './palette-mode';

const TILE_CLASS =
  'flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-[6px] text-[13px]';

export interface NodePaletteProps {
  flowType: FlowDefinition['flow_type'];
  definition: FlowDefinition;
  manifests: Map<string, NodeManifest>;
  onAdd: (manifest: NodeManifest) => void;
  /** Crew "Add member" action — appends a blank member to the lead (Task 2.2). */
  onAddMember?: () => void;
}

export function NodePalette({
  flowType,
  definition,
  manifests,
  onAdd,
  onAddMember,
}: NodePaletteProps) {
  const [query, setQuery] = useState('');
  const sections = useMemo(
    () => paletteEntries(flowType, manifests, definition, query),
    [flowType, manifests, definition, query],
  );
  const isCrew = flowType === 'crew';

  function onDragStart(event: DragEvent, item: PaletteNodeItem) {
    if (item.disabled) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.setData(PALETTE_DRAG_TYPE, item.manifest.name);
    event.dataTransfer.effectAllowed = 'move';
  }

  function renderItem(item: PaletteItem) {
    if (item.itemKind === 'action') {
      return (
        <button
          key={item.key}
          type="button"
          disabled={item.disabled}
          title={item.disabled ? item.disabledReason : item.label}
          className={cn(
            'mb-1.5 flex w-full items-center gap-2.5 rounded-[8px] border border-dashed border-hairline-2 bg-surface px-2.5 py-2 text-left text-[13px] font-[550] text-ink',
            item.disabled
              ? 'cursor-not-allowed opacity-45'
              : 'cursor-pointer hover:border-brand hover:shadow-card',
          )}
          onClick={() => !item.disabled && item.action === 'add-member' && onAddMember?.()}
        >
          <span aria-hidden className={cn(TILE_CLASS, KIND_TILE.ai_sub.className)}>
            {item.glyph}
          </span>
          {item.label}
        </button>
      );
    }

    if (item.itemKind === 'link') {
      const className = cn(
        'mb-1.5 flex w-full items-center gap-2.5 rounded-[8px] border border-hairline bg-surface px-2.5 py-2 text-left text-[13px] font-[550] text-ink',
        item.disabled
          ? 'cursor-not-allowed opacity-45'
          : 'cursor-pointer hover:border-brand hover:shadow-card',
      );
      const body = (
        <>
          <span aria-hidden className={cn(TILE_CLASS, KIND_TILE.ai_sub.className)}>
            {item.glyph}
          </span>
          {item.label}
        </>
      );
      if (item.disabled || item.href === null) {
        return (
          <div key={item.key} className={className} title={item.disabledReason} aria-disabled>
            {body}
          </div>
        );
      }
      return (
        <Link key={item.key} to={item.href} className={className}>
          {body}
        </Link>
      );
    }

    const tile = KIND_TILE[item.manifest.kind];
    return (
      <button
        key={item.manifest.name}
        type="button"
        draggable={!item.disabled}
        disabled={item.disabled}
        title={item.disabled ? item.disabledReason : item.manifest.description}
        className={cn(
          'mb-1.5 flex w-full items-center gap-2.5 rounded-[8px] border border-hairline bg-surface px-2.5 py-2 text-left text-[13px] font-[550] text-ink',
          item.disabled
            ? 'cursor-not-allowed opacity-45'
            : 'cursor-grab hover:border-brand hover:shadow-card',
        )}
        onDragStart={(event) => onDragStart(event, item)}
        onClick={() => !item.disabled && onAdd(item.manifest)}
      >
        <span aria-hidden className={cn(TILE_CLASS, tile.className)}>
          {tile.glyph}
        </span>
        {item.manifest.display_name}
      </button>
    );
  }

  return (
    <aside className="flex min-h-0 flex-col overflow-y-auto border-r border-hairline bg-surface">
      <div className="sticky top-0 z-[2] bg-surface px-4 pt-3.5 pb-2.5 text-[13.5px] font-[650] text-ink">
        {PALETTE_HEADER[flowType]}
      </div>
      <div className="flex-1 px-4 pb-6">
        <input
          type="search"
          className="w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink placeholder:text-ink-3"
          placeholder={isCrew ? 'Search…' : 'Search steps…'}
          aria-label={isCrew ? 'Search the crew palette' : 'Search steps'}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {sections.length === 0 && (
          <p className="mt-4 text-[12.5px] text-ink-3">
            {isCrew ? 'No matches for' : 'No steps match'} “{query.trim()}”.
          </p>
        )}
        {sections.map((section) => (
          <div key={section.key}>
            <div className="mt-4 mb-1.5 text-[10.5px] font-semibold tracking-[.08em] text-ink-3 uppercase">
              {section.title}
            </div>
            {section.items.map(renderItem)}
          </div>
        ))}
        <p className="mt-4 text-[12.5px] text-ink-3">
          {isCrew
            ? 'Add the lead agent, then open it to attach a model, tools, and skills.'
            : 'Drag a step onto the canvas, or click to add it.'}
        </p>
      </div>
    </aside>
  );
}
