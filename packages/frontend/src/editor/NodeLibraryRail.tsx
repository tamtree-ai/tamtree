/**
 * The node library — a shelf docked to the top of the canvas.
 *
 * It replaces the 240px left sidebar in pipeline mode. The sidebar answered
 * "what can this thing do?" by making you scroll a vertical list past the one
 * thing you were looking for, and it spent a sixth of a 1440px screen doing it
 * — permanently, whether you were adding a step or not.
 *
 * The rail is a **shelf**: always visible, one horizontal scroll, the whole
 * library at a glance. It is not a browser — search depth, insert-eligibility
 * and a full grid belong to the picker popup (PR 6), which the "More" tile at
 * the end of the strip opens. Two surfaces, one job each, one data layer
 * (`paletteEntries`/`groupByCategory` — the same manifests the old palette read,
 * so nothing here can list a step that isn't real).
 *
 * Layout decisions worth keeping:
 *
 * - **Docked, not floating.** It sits in real flex flow directly under the
 *   toolbar, sharing its border, with no gap, shadow or rounding. A floating
 *   card over the canvas reads as a thing *on* the workflow; this is chrome.
 *   Being real layout also means `fitView` needs no inset maths — the canvas
 *   element's own height already excludes the rail.
 * - **Tabs wrap, never scroll sideways.** Ten-plus categories don't fit one
 *   line at 1280, and a horizontally-scrolling tab row hides its tail with no
 *   affordance — the categories at the end become unreachable without
 *   scrubbing. Wrapping costs one row of height in the worst case and keeps
 *   every category clickable.
 * - **Group dividers, not lead cards.** The tab row already names every
 *   category with a live count; repeating name+count as a card mid-strip was
 *   the same information twice and broke the strip's row rhythm.
 */

import { useEffect, useMemo, useRef, useState, type DragEvent } from 'react';

import { cn } from '../lib/utils';
import { agenticSections, isAgentic } from './agentic-collection';
import { NodeIcon } from './node-icons';
import { PALETTE_DRAG_TYPE } from './NodePalette';
import { groupByCategory } from './palette-mode';
import { tileFor } from './tiles';
import type { FlowDefinition, NodeManifest } from './types';

/** The two pseudo-tabs that aren't categories. */
const ALL = '__all__';
const AGENTIC = '__agentic__';

export interface NodeLibraryRailProps {
  manifests: Map<string, NodeManifest>;
  /** Types that must never be offered here (the crew lead in a pipeline). */
  excludeTypes?: ReadonlySet<string>;
  onAdd: (manifest: NodeManifest) => void;
  /** Opens the picker popup (PR 6). The "More" tile renders only with this. */
  onBrowseAll?: () => void;
  flowType?: FlowDefinition['flow_type'];
  /** Controlled collapse. Omit both and the rail owns its own state, which is
   *  what every test and the default mount do; supply both and something else
   *  can toggle it too (⌘K's "Toggle node library"). */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

interface Group {
  key: string;
  label: string;
  items: NodeManifest[];
}

export function NodeLibraryRail({
  manifests,
  excludeTypes,
  onAdd,
  onBrowseAll,
  open: openProp,
  onOpenChange,
}: NodeLibraryRailProps) {
  const [query, setQuery] = useState('');
  const [tab, setTab] = useState<string>(ALL);
  const [uncontrolledOpen, setUncontrolledOpen] = useState(true);
  const open = openProp ?? uncontrolledOpen;
  const toggle = () => {
    if (onOpenChange) onOpenChange(!open);
    else setUncontrolledOpen((value) => !value);
  };
  /** The manifest under the pointer, whose description takes over the subtitle
   *  — descriptions cost no chrome this way, and the header row was otherwise
   *  half empty. */
  const [hovered, setHovered] = useState<NodeManifest | null>(null);
  const strip = useRef<HTMLDivElement>(null);

  const offered = useMemo(
    () => [...manifests.values()].filter((manifest) => !excludeTypes?.has(manifest.name)),
    [manifests, excludeTypes],
  );

  /** Search-filtered, but *not* category-filtered — the tab counts have to
   *  reflect "where are my matches", which means ignoring the active tab. */
  const searched = useMemo(() => groupByCategory(offered, query), [offered, query]);
  const searchedFlat = useMemo(() => searched.flatMap(([, items]) => items), [searched]);
  const agentic = useMemo(() => agenticSections(searchedFlat), [searchedFlat]);
  const agenticCount = useMemo(
    () => agentic.reduce((total, [, items]) => total + items.length, 0),
    [agentic],
  );

  const tabs = useMemo(
    () => [
      { key: ALL, label: 'All', count: searchedFlat.length, brand: false },
      { key: AGENTIC, label: '✦ Agentic AI', count: agenticCount, brand: true },
      ...searched.map(([category, items]) => ({
        key: category,
        label: category,
        count: items.length,
        brand: false,
      })),
    ],
    [searched, searchedFlat, agenticCount],
  );

  /** The strip's contents for the active tab, already grouped for dividers. */
  const groups = useMemo<Group[]>(() => {
    if (tab === AGENTIC) {
      return agentic.map(([chapter, items]) => ({ key: chapter, label: chapter, items }));
    }
    if (tab === ALL) {
      /* All is the library **by category**, with a ✦ on every member of the
         curated collection. Two designs were tried first and both were worse:
         leading the strip with an Agentic group *and* keeping its members in
         their categories showed ten tiles twice, so a shelf whose tab says 48
         scrolled past 58; leading with the group and removing them from their
         categories de-duplicated but erased every ✦, which is the one thing
         that shows the agent surface running through the whole library.
         So the collection leads where "first" is actually visible — the tab
         row — and its narrative lives under its own tab. */
      return searched.map(([category, items]) => ({ key: category, label: category, items }));
    }
    const match = searched.find(([category]) => category === tab);
    return match ? [{ key: match[0], label: match[0], items: match[1] }] : [];
  }, [tab, searched, agentic, agenticCount]);

  // A tab can vanish under you: type a query that no longer matches the active
  // category and the strip would silently render nothing with no way back.
  useEffect(() => {
    if (tab === ALL || tab === AGENTIC) return;
    if (!searched.some(([category]) => category === tab)) setTab(ALL);
  }, [searched, tab]);

  const total = searchedFlat.length;
  const subtitle = hovered
    ? hovered.description
    : `${total} step${total === 1 ? '' : 's'}${query.trim() ? ' match your search' : ' you can add'}`;

  function onDragStart(event: DragEvent, manifest: NodeManifest) {
    event.dataTransfer.setData(PALETTE_DRAG_TYPE, manifest.name);
    event.dataTransfer.effectAllowed = 'move';
  }

  function scrollStrip(direction: -1 | 1) {
    strip.current?.scrollBy({ left: direction * 320, behavior: 'smooth' });
  }

  return (
    <section
      aria-label="Node library"
      data-open={open || undefined}
      /* Docked chrome: shares the toolbar's border, no gap, no shadow, no
         rounding. `overflow-hidden` is what makes the collapse a clean
         max-height transition rather than a jumping reflow. */
      className="shrink-0 overflow-hidden border-b border-hairline bg-surface transition-[max-height] duration-short ease-standard"
      style={{ maxHeight: open ? 168 : 37 }}
    >
      <div className="flex items-center gap-3 px-4 pt-2">
        <button
          type="button"
          onClick={toggle}
          aria-expanded={open}
          className="flex shrink-0 items-center gap-1.5 text-[13px] font-[650] text-ink hover:text-brand-ink"
        >
          <span
            aria-hidden
            className={cn(
              'inline-block text-[10px] text-ink-3 transition-transform duration-short ease-standard',
              open && 'rotate-90',
            )}
          >
            ▶
          </span>
          Node library
        </button>
        <span className="min-w-0 flex-1 truncate text-[12px] text-ink-3">{subtitle}</span>
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search steps…"
          aria-label="Search steps"
          className="w-44 shrink-0 rounded-[8px] border border-hairline-2 bg-surface px-2.5 py-1 text-[12.5px] text-ink placeholder:text-ink-3"
        />
      </div>

      {/* The body is *unmounted* when collapsed, not merely clipped. Clipping
          with `max-height` zeroes an element's height but not its width or its
          focusability, so a collapsed rail still hands tab focus to controls
          nobody can see — and a `display:none` class only fixes that where a
          stylesheet is actually loaded. Not rendering it is true everywhere. */}
      {open && (
        <div>
        <div role="tablist" aria-label="Step categories" className="flex flex-wrap gap-1 px-4 pt-1.5">
          {tabs.map((entry) => (
            <button
              key={entry.key}
              type="button"
              role="tab"
              aria-selected={tab === entry.key}
              onClick={(event) => {
                // A tab click re-renders the tab row, which detaches the
                // clicked button — an outside-click handler that walks up from
                // `event.target` then finds nothing and treats it as a canvas
                // click, silently dropping the selection.
                event.stopPropagation();
                setTab(entry.key);
              }}
              className={cn(
                'rounded-full px-2.5 py-[3px] text-[11.5px] font-semibold transition-colors duration-micro ease-standard',
                tab === entry.key
                  ? 'bg-brand text-white'
                  : entry.brand
                    ? 'bg-brand-soft text-brand-ink hover:bg-brand-soft-2'
                    : 'text-ink-2 hover:bg-surface-2',
              )}
            >
              {entry.label}
              <span className="ml-1 tabular-nums opacity-60">{entry.count}</span>
            </button>
          ))}
        </div>

        <div className="relative">
          {/* Edge fades say "there is more this way" without taking a row. */}
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 left-0 z-[1] w-8 bg-gradient-to-r from-surface to-transparent"
          />
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 right-0 z-[1] w-8 bg-gradient-to-l from-surface to-transparent"
          />
          <button
            type="button"
            aria-label="Scroll left"
            onClick={() => scrollStrip(-1)}
            className="absolute left-1 top-1/2 z-[2] hidden size-6 -translate-y-1/2 items-center justify-center rounded-full border border-hairline bg-surface text-[11px] text-ink-2 shadow-card hover:text-ink group-hover/rail:flex md:flex"
          >
            ‹
          </button>
          <button
            type="button"
            aria-label="Scroll right"
            onClick={() => scrollStrip(1)}
            className="absolute right-1 top-1/2 z-[2] hidden size-6 -translate-y-1/2 items-center justify-center rounded-full border border-hairline bg-surface text-[11px] text-ink-2 shadow-card hover:text-ink group-hover/rail:flex md:flex"
          >
            ›
          </button>

          <div
            ref={strip}
            onMouseLeave={() => setHovered(null)}
            className="flex items-stretch gap-1 overflow-x-auto px-9 py-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
          >
            {groups.length === 0 && (
              <p className="px-1 py-4 text-[12.5px] text-ink-3">
                No steps match “{query.trim()}”.{' '}
                <button
                  type="button"
                  onClick={() => setQuery('')}
                  className="font-semibold text-brand-ink hover:underline"
                >
                  Clear the search
                </button>
              </p>
            )}
            {groups.map((group, index) => (
              <div key={group.key} className="flex items-stretch gap-1">
                {/* One divider language for every group break — a category run
                    in All, a chapter in Agentic AI. Vertical text so a label
                    costs 14px of width rather than a whole row of height. */}
                {(groups.length > 1 || index > 0) && (
                  <span
                    aria-hidden
                    className={cn(
                      'ml-1 mr-1.5 flex w-[14px] shrink-0 items-center justify-center border-l border-hairline-2 pl-0.5 text-[9px] font-bold tracking-[.08em] uppercase',
                      group.key === AGENTIC ? 'text-brand-ink' : 'text-ink-3',
                    )}
                    style={{ writingMode: 'vertical-rl' }}
                  >
                    {group.label}
                  </span>
                )}
                {group.items.map((manifest) => (
                  <RailTile
                    key={manifest.name}
                    manifest={manifest}
                    /* The ✦ says "this is part of the agent story" — which is
                       noise inside the agent story itself, where every tile
                       would carry one. It marks members only where they appear
                       among non-members. */
                    agenticMark={tab !== AGENTIC && group.key !== AGENTIC}
                    onAdd={onAdd}
                    onDragStart={onDragStart}
                    onHover={setHovered}
                  />
                ))}
              </div>
            ))}
            {onBrowseAll && (
              <button
                type="button"
                onClick={onBrowseAll}
                title="Browse the whole library"
                className="ml-2 flex w-[74px] shrink-0 flex-col items-center gap-1 rounded-[10px] border border-dashed border-hairline-2 px-1 py-1.5 text-ink-3 hover:border-brand hover:text-brand-ink"
              >
                <span className="flex size-[34px] items-center justify-center rounded-[9px] text-[16px]">
                  ⋯
                </span>
                <span className="w-full truncate text-center text-[10.5px] font-semibold">More</span>
              </button>
            )}
          </div>
        </div>
        </div>
      )}
    </section>
  );
}

function RailTile({
  manifest,
  agenticMark,
  onAdd,
  onDragStart,
  onHover,
}: {
  manifest: NodeManifest;
  agenticMark: boolean;
  onAdd: (manifest: NodeManifest) => void;
  onDragStart: (event: DragEvent, manifest: NodeManifest) => void;
  onHover: (manifest: NodeManifest | null) => void;
}) {
  const tile = tileFor(manifest);
  return (
    <button
      type="button"
      draggable
      title={manifest.description}
      onClick={() => onAdd(manifest)}
      onDragStart={(event) => onDragStart(event, manifest)}
      onMouseEnter={() => onHover(manifest)}
      onFocus={() => onHover(manifest)}
      className="group flex w-[74px] shrink-0 cursor-grab flex-col items-center gap-1 rounded-[10px] px-1 py-1.5 hover:bg-surface-2"
    >
      <span
        aria-hidden
        className={cn(
          'relative flex size-[34px] items-center justify-center rounded-[9px]',
          tile.className,
        )}
      >
        <NodeIcon type={manifest.name} manifest={manifest} size={20} />
        {/* The ✦ mark: the agentic surface stays visible where it is mixed in
            with everything else, not only inside its own tab. */}
        {agenticMark && isAgentic(manifest.name) && (
          <span className="absolute -right-1 -top-1 text-[9px] leading-none text-brand">✦</span>
        )}
      </span>
      <span className="w-full truncate text-center text-[10.5px] font-semibold text-ink-2 group-hover:text-ink">
        {manifest.display_name}
      </span>
    </button>
  );
}
