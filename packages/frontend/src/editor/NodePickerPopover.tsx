/**
 * The step picker — the library's **browsing** surface.
 *
 * The rail is the shelf: always there, one scroll, "what can this thing do?".
 * This is the other half: search depth, the whole catalogue in one grid, and
 * eligibility rules the shelf doesn't carry. One popup, several entry points
 * (the rail's "More" tile, PR 7's edge-insert, PR 8's ⌘K), so there is never a
 * second browsing UI to learn.
 *
 * Three layout decisions, each replacing something that failed:
 *
 * - **A vertical category rail, not a chip row.** A horizontal row of category
 *   chips only works while they fit one line; past that it scrolls sideways
 *   and the tail is unreachable without scrubbing — the last categories are
 *   literally invisible. A vertical rail takes any number, keeps every label
 *   readable, and has room for per-category counts.
 * - **Counts ignore the active category.** They exist to answer "where are my
 *   matches", which is only useful *before* you pick a category. Filtering them
 *   by the current pick would make every other row read zero.
 * - **The selection ring goes on the icon, not the card.** A ring around the
 *   icon+label block boxes in ragged two-line names and reads as a card, which
 *   these are not — they're icons with captions.
 *
 * Ineligible entries render **disabled with a reason**, never hidden. When PR 7
 * opens this in insert mode, "why can't I put a trigger here?" has to have an
 * answer on screen; a silently shorter list makes the user doubt the search.
 */

import { useEffect, useMemo, useRef, useState } from 'react';

import { useBodyScrollLock } from '../lib/scroll-lock';
import { useDialogStack } from '../lib/dialog-stack';
import { useFocusTrap } from '../lib/focus-trap';
import { cn } from '../lib/utils';
import { isAgentic } from './agentic-collection';
import { NodeIcon } from './node-icons';
import { PALETTE_DRAG_TYPE } from './NodePalette';
import { groupByCategory } from './palette-mode';
import { tileFor } from './tiles';
import type { NodeManifest } from './types';

/** Grid width. Four columns of icon tiles is what a 664px panel fits without
 *  the names truncating, and four is enough that arrow-key navigation stays
 *  predictable — a wider grid makes "down" a long jump. */
const COLUMNS = 4;
const ALL = '__all__';

/** Why a step can't be added here, or null when it can. */
export type EligibilityCheck = (manifest: NodeManifest) => string | null;

export interface NodePickerPopoverProps {
  open: boolean;
  onClose: () => void;
  manifests: Map<string, NodeManifest>;
  /** Types never offered at all (the crew lead in a pipeline). Distinct from
   *  ineligibility: these aren't refused, they simply aren't part of this
   *  flow's vocabulary. */
  excludeTypes?: ReadonlySet<string>;
  onPick: (manifest: NodeManifest) => void;
  /** Insert mode (PR 7): why each step can or can't go in this position. */
  eligibility?: EligibilityCheck;
  /** Replaces the default heading, e.g. "Insert a step between A and B". */
  title?: string;
  /** Search text to open with. ⌘K hands over whatever you typed when it
   *  matched no command, so "I typed a word and pressed Enter" carries
   *  through to the one surface that can act on it. Read once, on open. */
  initialQuery?: string;
}

export function NodePickerPopover({
  open,
  onClose,
  manifests,
  excludeTypes,
  onPick,
  eligibility,
  title,
  initialQuery,
}: NodePickerPopoverProps) {
  const [query, setQuery] = useState('');
  /* Read on the open transition only. Watching the prop instead would retype
     the search under the user's fingers whenever the caller re-rendered. */
  const opensWith = useRef(initialQuery);
  opensWith.current = initialQuery;
  const [category, setCategory] = useState<string>(ALL);
  const [cursor, setCursor] = useState(0);
  const panel = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);

  useBodyScrollLock(open);
  useFocusTrap(open, panel);
  const depth = useDialogStack(open, onClose);

  const offered = useMemo(
    () => [...manifests.values()].filter((manifest) => !excludeTypes?.has(manifest.name)),
    [manifests, excludeTypes],
  );

  /** Search-filtered and grouped, *before* the category pick — the rail's
   *  counts read from this, so they say where the matches are. */
  const searched = useMemo(() => groupByCategory(offered, query), [offered, query]);
  const searchedCount = useMemo(
    () => searched.reduce((total, [, items]) => total + items.length, 0),
    [searched],
  );

  const groups = useMemo(
    () => (category === ALL ? searched : searched.filter(([name]) => name === category)),
    [searched, category],
  );
  /** Flat, in render order — the arrow keys walk this. */
  const flat = useMemo(() => groups.flatMap(([, items]) => items), [groups]);

  // Reset the cursor whenever the visible set changes under it, so Enter can
  // never fire on a step that scrolled out of existence two keystrokes ago.
  useEffect(() => setCursor(0), [query, category]);

  // A category can stop matching as you type; drop back to All rather than
  // showing an empty grid with no way out.
  useEffect(() => {
    if (category === ALL) return;
    if (!searched.some(([name]) => name === category)) setCategory(ALL);
  }, [searched, category]);

  useEffect(() => {
    if (open) {
      setQuery(opensWith.current ?? '');
      search.current?.focus();
    } else {
      setQuery('');
      setCategory(ALL);
    }
  }, [open]);

  if (!open) return null;

  function move(delta: number) {
    setCursor((current) => Math.min(flat.length - 1, Math.max(0, current + delta)));
  }

  function commit(manifest: NodeManifest | undefined) {
    if (!manifest) return;
    if (eligibility?.(manifest)) return; // refused, with the reason already on screen
    onPick(manifest);
    onClose();
  }

  function onKeyDown(event: React.KeyboardEvent) {
    switch (event.key) {
      case 'ArrowRight':
        event.preventDefault();
        move(1);
        break;
      case 'ArrowLeft':
        event.preventDefault();
        move(-1);
        break;
      case 'ArrowDown':
        event.preventDefault();
        move(COLUMNS);
        break;
      case 'ArrowUp':
        event.preventDefault();
        move(-COLUMNS);
        break;
      case 'Enter':
        event.preventDefault();
        commit(flat[cursor]);
        break;
      default:
        break;
    }
  }

  return (
    <div
      style={{ zIndex: 50 + depth }}
      role="presentation"
      onClick={onClose}
      /* Top-aligned at 14vh rather than centred: the popup is tall, and a
         vertically-centred tall panel jumps as its content changes height. */
      className="fixed inset-0 flex items-start justify-center bg-black/35 p-4 pt-[14vh] backdrop-blur-[4px] animate-[fadeIn_150ms_ease_forwards]"
    >
      <div
        ref={panel}
        role="dialog"
        aria-modal
        aria-label={title ?? 'Add a step'}
        onClick={(event) => event.stopPropagation()}
        onKeyDown={onKeyDown}
        className="flex max-h-[72vh] w-full max-w-[664px] flex-col overflow-hidden rounded-[16px] border border-hairline bg-surface shadow-card-lg animate-[slideUp_200ms_cubic-bezier(0.16,1,0.3,1)_forwards]"
      >
        {/* `flex:none` on the fixed bands and `min-h-0` on the scrolling one:
            flex children shrink by default, so under `max-height` the search
            row and the category rail collapse and clip their own content. */}
        <div className="flex flex-none items-center gap-2 border-b border-hairline px-4 py-3">
          <span aria-hidden className="text-[13px] text-ink-3">
            ⌕
          </span>
          <input
            ref={search}
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={title ?? 'Search all steps…'}
            /* Not the title, even in insert mode: the dialog already carries
               it, and a search box announced as "Insert a step between A and
               B" says nothing about what typing into it does. */
            aria-label="Search all steps"
            className="min-w-0 flex-1 bg-transparent text-[14px] text-ink outline-none placeholder:text-ink-3"
          />
          <span className="shrink-0 text-[11.5px] tabular-nums text-ink-3">
            {searchedCount} step{searchedCount === 1 ? '' : 's'}
          </span>
        </div>

        <div className="flex min-h-0 flex-1">
          <nav
            aria-label="Categories"
            className="flex w-[196px] flex-none flex-col gap-px overflow-y-auto border-r border-hairline bg-surface-2 p-2"
          >
            <CategoryRow
              label="All steps"
              count={searchedCount}
              active={category === ALL}
              onClick={() => setCategory(ALL)}
            />
            {searched.map(([name, items]) => (
              <CategoryRow
                key={name}
                label={name}
                count={items.length}
                active={category === name}
                onClick={() => setCategory(name)}
              />
            ))}
          </nav>

          <div className="min-h-0 flex-1 overflow-y-auto p-3">
            {flat.length === 0 ? (
              <p className="px-2 py-8 text-center text-[13px] text-ink-3">
                Nothing matches “{query.trim()}”.
              </p>
            ) : (
              groups.map(([name, items]) => (
                <section key={name} className="mb-2">
                  {/* The header is redundant once a single category is picked —
                      the rail already says which one. */}
                  {category === ALL && (
                    <h3 className="px-1 pb-1 pt-2 text-[10.5px] font-semibold tracking-[.08em] text-ink-3 uppercase">
                      {name}
                    </h3>
                  )}
                  <div className="grid grid-cols-4 gap-1">
                    {items.map((manifest) => (
                      <PickerTile
                        key={manifest.name}
                        manifest={manifest}
                        active={flat[cursor]?.name === manifest.name}
                        disabledReason={eligibility?.(manifest) ?? null}
                        onPick={() => commit(manifest)}
                        onHover={() =>
                          setCursor(flat.findIndex((entry) => entry.name === manifest.name))
                        }
                      />
                    ))}
                  </div>
                </section>
              ))
            )}
          </div>
        </div>

        <div className="flex flex-none items-center gap-4 border-t border-hairline bg-surface-2 px-4 py-2 text-[10.5px] text-ink-3">
          <span>↑↓←→ move</span>
          <span>⏎ add</span>
          <span>esc close</span>
        </div>
      </div>
    </div>
  );
}

function CategoryRow({
  label,
  count,
  active,
  onClick,
}: {
  label: string;
  count: number;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'flex items-center gap-2 rounded-[7px] px-2.5 py-1.5 text-left text-[12.5px] transition-colors duration-micro ease-standard',
        active ? 'bg-surface font-semibold text-ink shadow-card' : 'text-ink-2 hover:bg-surface',
      )}
    >
      <span className="min-w-0 flex-1 truncate">{label}</span>
      <span className="shrink-0 tabular-nums text-[11px] text-ink-3">{count}</span>
    </button>
  );
}

function PickerTile({
  manifest,
  active,
  disabledReason,
  onPick,
  onHover,
}: {
  manifest: NodeManifest;
  active: boolean;
  disabledReason: string | null;
  onPick: () => void;
  onHover: () => void;
}) {
  const tile = tileFor(manifest);
  const disabled = disabledReason !== null;
  return (
    <button
      type="button"
      draggable={!disabled}
      disabled={disabled}
      title={disabledReason ?? manifest.description}
      onClick={onPick}
      onMouseEnter={onHover}
      onFocus={onHover}
      onDragStart={(event) => {
        event.dataTransfer.setData(PALETTE_DRAG_TYPE, manifest.name);
        event.dataTransfer.effectAllowed = 'move';
      }}
      /* No card: no border, no background. These are icons with captions, and
         boxing them made ragged two-line names look like broken cards. */
      className={cn(
        'group flex flex-col items-center gap-1.5 rounded-[10px] px-1 py-2 text-center',
        disabled ? 'cursor-not-allowed opacity-45' : 'cursor-pointer',
      )}
    >
      <span
        aria-hidden
        className={cn(
          'relative flex size-[42px] items-center justify-center rounded-[11px] transition-shadow duration-micro ease-standard',
          tile.className,
          active && !disabled && 'shadow-[0_0_0_2px_var(--brand)]',
        )}
      >
        <NodeIcon type={manifest.name} manifest={manifest} size={26} />
        {isAgentic(manifest.name) && (
          <span className="absolute -right-1 -top-1 text-[9px] leading-none text-brand">✦</span>
        )}
      </span>
      <span
        className={cn(
          'line-clamp-2 text-[11px] font-medium leading-[1.25] transition-[color,transform] duration-micro ease-standard',
          active && !disabled ? 'scale-[1.04] font-semibold text-brand-ink' : 'text-ink-2',
        )}
      >
        {manifest.display_name}
      </span>
      {disabled && (
        <span className="line-clamp-2 text-[9.5px] leading-[1.2] text-ink-3">{disabledReason}</span>
      )}
    </button>
  );
}
