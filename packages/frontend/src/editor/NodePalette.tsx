/**
 * The flow editor's left panel, after the demo's `.panel.side-left`:
 * searchable step list. Its *contents* are decided by `palette-mode.ts` per
 * flow type (IC5) — this file only renders sections. Pipeline items drag onto
 * the canvas (`application/tamtree-node` carries the manifest name) or add on
 * click; crew items are the lead Agent and members. Since Task 3.2b nothing in
 * the palette navigates away from the flow — capabilities are configured on the
 * canvas, through the read-through tiles and the member inspector.
 */

import { useMemo, useState, type DragEvent } from 'react';

import { cn } from '../lib/utils';
import { CREW_LEAD_TYPES } from './flow-lint';
import {
  PALETTE_HEADER,
  paletteEntries,
  type PaletteItem,
  type PaletteNodeItem,
} from './palette-mode';
import { NodeIcon } from './node-icons';
import { KIND_TILE, tileFor, tileStyle } from './tiles';
import type { FlowDefinition, NodeManifest } from './types';

export const PALETTE_DRAG_TYPE = 'application/tamtree-node';

// Re-exported: `groupByCategory` now lives in the pure `palette-mode` module,
// but callers (and its test) still import it from here.
export { groupByCategory } from './palette-mode';

const TILE_CLASS =
  'flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-sm text-sm';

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
  /* R2-F-013, and the surviving part of R2-F-001: this hint used to render
     one sentence unconditionally, including once a lead existed and was
     already bound to an agent — which is exactly the state run-02 was in
     when it filed a false P0 ("can't bind an agent to the crew lead"). The
     picker was reachable the whole time; the hint just never said so. */
  const leadNode = definition.nodes.find((node) => CREW_LEAD_TYPES.has(node.type));
  const leadBound = Boolean(leadNode && typeof leadNode.params.agent_id === 'string' && leadNode.params.agent_id);
  const crewHint = !leadNode
    ? 'Add the lead agent, then select it to choose which agent it is.'
    : !leadBound
      ? 'Select the lead to choose which agent it is.'
      : 'Select the lead, then click a tile below the canvas to give it tools and skills.';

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
            'mb-1.5 flex w-full items-center gap-2.5 rounded-btn border border-dashed border-line-2 bg-surface px-2.5 py-2 text-left text-sm font-[550] text-ink',
            item.disabled
              ? 'cursor-not-allowed opacity-45'
              : 'cursor-pointer hover:border-brand hover:',
          )}
          onClick={() => !item.disabled && item.action === 'add-member' && onAddMember?.()}
        >
          <span aria-hidden className={TILE_CLASS} style={tileStyle(KIND_TILE.ai_sub)}>
            {item.glyph}
          </span>
          {item.label}
        </button>
      );
    }

    // Category colour and the type's own drawing — the same lookup the canvas
    // uses, so a step looks the same in the palette as it will on the canvas.
    const tile = tileFor(item.manifest);
    return (
      <button
        key={item.manifest.name}
        type="button"
        draggable={!item.disabled}
        disabled={item.disabled}
        title={item.disabled ? item.disabledReason : item.manifest.description}
        className={cn(
          'mb-1.5 flex w-full items-center gap-2.5 rounded-btn border border-line bg-surface px-2.5 py-2 text-left text-sm font-[550] text-ink',
          item.disabled
            ? 'cursor-not-allowed opacity-45'
            : 'cursor-grab hover:border-brand hover:',
        )}
        onDragStart={(event) => onDragStart(event, item)}
        onClick={() => !item.disabled && onAdd(item.manifest)}
      >
        {/* The chip is painted from the tile's one colour (`tileStyle`), which
            is the same style object the canvas node uses — so "a step looks the
            same in the palette as it will on the canvas" is enforced by the
            shared derivation rather than by two class lists agreeing. */}
        <span aria-hidden className={TILE_CLASS} style={tileStyle(tile)}>
          <NodeIcon type={item.manifest.name} manifest={item.manifest} size={16} />
        </span>
        <span className="min-w-0 flex-1 truncate">{item.manifest.display_name}</span>
        {item.manifest.tier === 'declarative' && (
          // H6/G9: provenance, not capability. A declarative node drags, drops,
          // configures and runs exactly like the one above it — the badge says
          // where it came from, which is the thing you cannot tell by looking.
          <span
            title="Authored in this workspace as YAML, not installed as code"
            className="shrink-0 rounded-sm border border-line-2 px-1 py-px text-xs font-semibold tracking-[.04em] text-ink-3 uppercase"
          >
            YAML
          </span>
        )}
      </button>
    );
  }

  return (
    <aside className="flex min-h-0 flex-col overflow-y-auto border-r border-line bg-surface">
      <div className="sticky top-0 z-[2] bg-surface px-4 pt-3.5 pb-2.5 text-sm font-[650] text-ink">
        {PALETTE_HEADER[flowType]}
      </div>
      <div className="flex-1 px-4 pb-6">
        <input
          type="search"
          className="w-full rounded-btn border border-line-2 bg-surface px-[11px] py-[7px] text-sm text-ink placeholder:text-ink-3"
          placeholder={isCrew ? 'Search…' : 'Search steps…'}
          aria-label={isCrew ? 'Search the crew palette' : 'Search steps'}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {sections.length === 0 && (
          <p className="mt-4 text-sm text-ink-3">
            {isCrew ? 'No matches for' : 'No steps match'} “{query.trim()}”.
          </p>
        )}
        {sections.map((section) => (
          <div key={section.key}>
            <div className="mt-4 mb-1.5 text-xs font-semibold tracking-[.08em] text-ink-3 uppercase">
              {section.title}
            </div>
            {section.items.map(renderItem)}
          </div>
        ))}
        <p className="mt-4 text-sm text-ink-3">
          {isCrew ? crewHint : 'Drag a step onto the canvas, or click to add it.'}
        </p>
      </div>
    </aside>
  );
}
