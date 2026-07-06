/**
 * The flow editor's left panel, after the demo's `.panel.side-left`:
 * searchable step list grouped by manifest category. Items drag onto the
 * canvas (`application/tamtree-node` carries the manifest name) or add on
 * click; the canvas owns where the node lands.
 */

import { useMemo, useState, type DragEvent } from 'react';

import { cn } from '../lib/utils';
import { KIND_TILE } from './tiles';
import type { NodeManifest } from './types';

export const PALETTE_DRAG_TYPE = 'application/tamtree-node';

function matches(manifest: NodeManifest, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return (
    manifest.display_name.toLowerCase().includes(needle) ||
    manifest.name.toLowerCase().includes(needle) ||
    manifest.description.toLowerCase().includes(needle)
  );
}

export function groupByCategory(
  manifests: Iterable<NodeManifest>,
  query = '',
): [string, NodeManifest[]][] {
  const groups = new Map<string, NodeManifest[]>();
  for (const manifest of manifests) {
    if (!matches(manifest, query)) continue;
    const bucket = groups.get(manifest.category) ?? [];
    bucket.push(manifest);
    groups.set(manifest.category, bucket);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([category, items]) => [
      category,
      items.sort((a, b) => a.display_name.localeCompare(b.display_name)),
    ]);
}

export interface NodePaletteProps {
  manifests: Map<string, NodeManifest>;
  onAdd: (manifest: NodeManifest) => void;
}

export function NodePalette({ manifests, onAdd }: NodePaletteProps) {
  const [query, setQuery] = useState('');
  const groups = useMemo(() => groupByCategory(manifests.values(), query), [manifests, query]);

  function onDragStart(event: DragEvent, manifest: NodeManifest) {
    event.dataTransfer.setData(PALETTE_DRAG_TYPE, manifest.name);
    event.dataTransfer.effectAllowed = 'move';
  }

  return (
    <aside className="flex min-h-0 flex-col overflow-y-auto border-r border-hairline bg-surface">
      <div className="sticky top-0 z-[2] bg-surface px-4 pt-3.5 pb-2.5 text-[13.5px] font-[650] text-ink">
        Add a step
      </div>
      <div className="flex-1 px-4 pb-6">
        <input
          type="search"
          className="w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink placeholder:text-ink-3"
          placeholder="Search steps…"
          aria-label="Search steps"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {groups.length === 0 && (
          <p className="mt-4 text-[12.5px] text-ink-3">No steps match “{query.trim()}”.</p>
        )}
        {groups.map(([category, items]) => (
          <div key={category}>
            <div className="mt-4 mb-1.5 text-[10.5px] font-semibold tracking-[.08em] text-ink-3 uppercase">
              {category}
            </div>
            {items.map((manifest) => {
              const tile = KIND_TILE[manifest.kind];
              return (
                <button
                  key={manifest.name}
                  type="button"
                  draggable
                  title={manifest.description}
                  className="mb-1.5 flex w-full cursor-grab items-center gap-2.5 rounded-[8px] border border-hairline bg-surface px-2.5 py-2 text-left text-[13px] font-[550] text-ink hover:border-brand hover:shadow-card"
                  onDragStart={(event) => onDragStart(event, manifest)}
                  onClick={() => onAdd(manifest)}
                >
                  <span
                    aria-hidden
                    className={cn(
                      'flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-[6px] text-[13px]',
                      tile.className,
                    )}
                  >
                    {tile.glyph}
                  </span>
                  {manifest.display_name}
                </button>
              );
            })}
          </div>
        ))}
        <p className="mt-4 text-[12.5px] text-ink-3">
          Drag a step onto the canvas, or click to add it.
        </p>
      </div>
    </aside>
  );
}
