/**
 * The add-step dialog — the **only** way to add a step (phase-4 T4.3).
 *
 * There used to be two surfaces. `NodeLibraryRail` was the shelf: a ~170px
 * strip docked above the canvas, always open, with a header row, a tab row that
 * wrapped to two lines at 1440px and a tile strip — whether or not you were
 * adding anything. `NodePickerPopover` was the browser behind its "More" tile.
 * The rail is deleted (user decision, 2026-08-14); this is what is left, and it
 * is now reached from every `+`: an edge's insert, the floating Add step
 * button, the empty-canvas CTA, `/`, and ⌘K.
 *
 * Three things changed from the popover it grew out of, all because it is now
 * the only surface rather than the deep one:
 *
 * - **A room to browse in, not a squint.** 880px × 70vh, centred, over a scrim
 *   — the Zapier app-picker shape. The popover's 664px four-column icon grid
 *   was sized to be secondary to a shelf that no longer exists.
 * - **Cards with descriptions, not captioned icons.** Once this is the only
 *   place the catalogue is described, "HTTP Request" alone is not enough to
 *   choose by; the manifest's one-line description does the work the rail's
 *   hover text used to.
 * - **A recently-used row.** The shelf's real advantage was that your usual
 *   six steps were on screen without a search. That is worth keeping, and it
 *   costs one row rather than 170px.
 *
 * Kept from the popover, because they were right:
 *
 * - **A vertical category panel, not a chip row.** A horizontal row only works
 *   while it fits one line; past that it either wraps (the rail's two-row
 *   problem) or scrolls sideways with its tail unreachable. A vertical panel
 *   takes any number of categories and has room for live counts.
 * - **Counts ignore the active category**, because they answer "where are my
 *   matches" — a question you ask *before* picking one.
 * - **Ineligible entries are disabled with a reason, never hidden.** "Why can't
 *   I put a trigger here?" has to have an answer on screen; a silently shorter
 *   list makes you doubt the search instead.
 */

import { Search, Sparkles } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { useBodyScrollLock } from '../lib/scroll-lock';
import { useDialogStack } from '../lib/dialog-stack';
import { useFocusTrap } from '../lib/focus-trap';
import { cn } from '../lib/utils';
import { agenticSections, isAgentic } from './agentic-collection';
import { pushRecentStep, readRecentSteps } from './editor-prefs';
import { NodeIcon } from './node-icons';
import { groupByCategory } from './palette-mode';
import { tileFor, tileStyle } from './tiles';
import type { NodeManifest } from './types';

const ALL = '__all__';
/** The curated agentic collection, which is a collection and not a category —
 *  see `agentic-collection.ts`. It gets its own row because the agent story
 *  spans four categories and none of them can tell it alone. */
const AGENTIC = '__agentic__';
const RECENT = '__recent__';

/** Why a step can't be added here, or null when it can. */
export type EligibilityCheck = (manifest: NodeManifest) => string | null;

export interface AddStepDialogProps {
  open: boolean;
  onClose: () => void;
  manifests: Map<string, NodeManifest>;
  /** Types never offered at all (the crew lead in a pipeline). Distinct from
   *  ineligibility: these aren't refused, they simply aren't part of this
   *  flow's vocabulary. */
  excludeTypes?: ReadonlySet<string>;
  onPick: (manifest: NodeManifest) => void;
  /** Insert mode: why each step can or can't go in this position. */
  eligibility?: EligibilityCheck;
  /** Replaces the default heading, e.g. "Insert a step between A and B". */
  title?: string;
  /** Search text to open with. ⌘K hands over whatever you typed when it
   *  matched no command, so "I typed a word and pressed Enter" carries
   *  through to the one surface that can act on it. Read once, on open. */
  initialQuery?: string;
}

export function AddStepDialog({
  open,
  onClose,
  manifests,
  excludeTypes,
  onPick,
  eligibility,
  title,
  initialQuery,
}: AddStepDialogProps) {
  const [query, setQuery] = useState('');
  /* Read on the open transition only. Watching the prop instead would retype
     the search under the user's fingers whenever the caller re-rendered. */
  const opensWith = useRef(initialQuery);
  opensWith.current = initialQuery;
  const [category, setCategory] = useState<string>(ALL);
  const [cursor, setCursor] = useState(0);
  const [recent, setRecent] = useState<string[]>([]);
  const panel = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);

  useBodyScrollLock(open);
  useFocusTrap(open, panel);
  const depth = useDialogStack(open, onClose);

  const offered = useMemo(
    () => [...manifests.values()].filter((manifest) => !excludeTypes?.has(manifest.name)),
    [manifests, excludeTypes],
  );

  /** Search-filtered and grouped, *before* the category pick — the panel's
   *  counts read from this, so they say where the matches are. */
  const searched = useMemo(() => groupByCategory(offered, query), [offered, query]);
  const searchedCount = useMemo(
    () => searched.reduce((total, [, items]) => total + items.length, 0),
    [searched],
  );
  /** The flat set of matches, for resolving the collection and recents against
   *  the current search rather than showing rows the search excluded. */
  const matched = useMemo(
    () => new Set(searched.flatMap(([, items]) => items.map((item) => item.name))),
    [searched],
  );

  const agentic = useMemo(
    () =>
      agenticSections(offered)
        .map(
          ([chapter, items]) =>
            [chapter, items.filter((item) => matched.has(item.name))] as [string, NodeManifest[]],
        )
        .filter(([, items]) => items.length > 0),
    [offered, matched],
  );
  const agenticCount = useMemo(
    () => agentic.reduce((total, [, items]) => total + items.length, 0),
    [agentic],
  );

  /* Resolved at render, never stored: a remembered type whose plugin has since
     been uninstalled is dropped rather than rendering a hole. */
  const recentManifests = useMemo(() => {
    const byName = new Map(offered.map((manifest) => [manifest.name, manifest]));
    return recent
      .map((name) => byName.get(name))
      .filter((manifest): manifest is NodeManifest => manifest !== undefined);
  }, [recent, offered]);
  const recentMatched = useMemo(
    () => recentManifests.filter((manifest) => matched.has(manifest.name)),
    [recentManifests, matched],
  );

  /** The sections the right-hand panel renders, for the active category. */
  const groups = useMemo((): [string, NodeManifest[]][] => {
    if (category === AGENTIC) return agentic;
    if (category === RECENT) return recentMatched.length ? [['Recently used', recentMatched]] : [];
    if (category !== ALL) return searched.filter(([name]) => name === category);
    // "All" leads with the recents row — the shelf's one real advantage, kept
    // at the cost of a row rather than a permanent strip. Only unsearched: once
    // you are typing, you want the matches, not your habits.
    return recentMatched.length && !query.trim()
      ? [['Recently used', recentMatched], ...searched]
      : searched;
  }, [category, agentic, recentMatched, searched, query]);

  /** Flat, in render order — the arrow keys walk this. A step can appear twice
   *  (recents *and* its category), so the cursor is an index, not a name. */
  const flat = useMemo(() => groups.flatMap(([, items]) => items), [groups]);

  // Reset the cursor whenever the visible set changes under it, so Enter can
  // never fire on a step that scrolled out of existence two keystrokes ago.
  useEffect(() => setCursor(0), [query, category]);

  // A category can stop matching as you type; drop back to All rather than
  // showing an empty grid with no way out.
  useEffect(() => {
    if (category === ALL || category === RECENT) return;
    if (category === AGENTIC) {
      if (agenticCount === 0) setCategory(ALL);
      return;
    }
    if (!searched.some(([name]) => name === category)) setCategory(ALL);
  }, [searched, category, agenticCount]);

  useEffect(() => {
    if (open) {
      setQuery(opensWith.current ?? '');
      setRecent(readRecentSteps());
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
    pushRecentStep(manifest.name);
    onPick(manifest);
    onClose();
  }

  function onKeyDown(event: React.KeyboardEvent) {
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault();
        move(1);
        break;
      case 'ArrowUp':
        event.preventDefault();
        move(-1);
        break;
      case 'Enter':
        event.preventDefault();
        commit(flat[cursor]);
        break;
      default:
        break;
    }
  }

  const categories: { key: string; label: string; count: number; agentic?: boolean }[] = [
    { key: ALL, label: 'All steps', count: searchedCount },
    ...(recentMatched.length
      ? [{ key: RECENT, label: 'Recently used', count: recentMatched.length }]
      : []),
    ...(agenticCount ? [{ key: AGENTIC, label: 'Agentic AI', count: agenticCount, agentic: true }] : []),
    ...searched.map(([name, items]) => ({ key: name, label: name, count: items.length })),
  ];

  return (
    <div
      style={{ zIndex: 50 + depth }}
      role="presentation"
      onClick={onClose}
      /* Centred, unlike the popover this replaces. That one was top-aligned at
         14vh because it was tall and its height changed as you typed; this one
         is a fixed 70vh, so it has nothing to jump about. */
      className="fixed inset-0 flex items-center justify-center bg-black/40 p-4 backdrop-blur-[4px] animate-[fadeIn_150ms_ease_forwards]"
    >
      <div
        ref={panel}
        role="dialog"
        aria-modal
        aria-label={title ?? 'Add a step'}
        data-testid="add-step-dialog"
        onClick={(event) => event.stopPropagation()}
        onKeyDown={onKeyDown}
        className="flex h-[70vh] max-h-[720px] w-full max-w-[880px] flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-pop animate-[slideUp_200ms_cubic-bezier(0.16,1,0.3,1)_forwards]"
      >
        {/* `flex-none` on the fixed bands and `min-h-0` on the scrolling one:
            flex children shrink by default, so under a fixed height the search
            row and the category panel collapse and clip their own content. */}
        <div className="flex flex-none items-center gap-2.5 border-b border-line px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-ink-3" aria-hidden />
          <input
            ref={search}
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={title ? `${title}…` : 'Search all steps…'}
            /* Not the title, even in insert mode: the dialog already carries
               it, and a search box announced as "Insert a step between A and
               B" says nothing about what typing into it does. */
            aria-label="Search all steps"
            className="min-w-0 flex-1 bg-transparent text-base text-ink outline-none placeholder:text-ink-3"
          />
          <span className="shrink-0 text-xs tabular-nums text-ink-3">
            {searchedCount} step{searchedCount === 1 ? '' : 's'}
          </span>
        </div>

        <div className="flex min-h-0 flex-1">
          <nav
            aria-label="Categories"
            className="flex w-[200px] flex-none flex-col gap-px overflow-y-auto border-r border-line bg-surface-2 p-2"
          >
            {categories.map((entry) => (
              <CategoryRow
                key={entry.key}
                label={entry.label}
                count={entry.count}
                agentic={entry.agentic}
                active={category === entry.key}
                onClick={() => setCategory(entry.key)}
              />
            ))}
          </nav>

          <div className="min-h-0 flex-1 overflow-y-auto p-3">
            {flat.length === 0 ? (
              <p className="px-2 py-10 text-center text-sm text-ink-3">
                Nothing matches “{query.trim()}”.
              </p>
            ) : (
              groups.map(([name, items], groupIndex) => (
                <section key={`${name}-${groupIndex}`} className="mb-3">
                  {/* The header is redundant once a single category is picked —
                      the panel already says which one — except for the recents
                      row, which is a section *inside* All. */}
                  {(category === ALL || category === AGENTIC) && (
                    <h3 className="px-1 pb-1.5 pt-1 text-xs font-semibold tracking-[.08em] text-ink-3 uppercase">
                      {name}
                    </h3>
                  )}
                  <div className="grid gap-1.5 [grid-template-columns:repeat(auto-fill,minmax(228px,1fr))]">
                    {items.map((manifest, index) => {
                      // Index within `flat`, so the same step listed twice
                      // (recents and its category) highlights the one you are on.
                      const flatIndex =
                        groups
                          .slice(0, groupIndex)
                          .reduce((total, [, group]) => total + group.length, 0) + index;
                      return (
                        <StepCard
                          key={`${name}-${manifest.name}`}
                          manifest={manifest}
                          active={cursor === flatIndex}
                          disabledReason={eligibility?.(manifest) ?? null}
                          onPick={() => commit(manifest)}
                          onHover={() => setCursor(flatIndex)}
                        />
                      );
                    })}
                  </div>
                </section>
              ))
            )}
          </div>
        </div>

        <div className="flex flex-none items-center gap-4 border-t border-line bg-surface-2 px-4 py-2 text-xs text-ink-3">
          <span>↑↓ move</span>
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
  agentic,
  onClick,
}: {
  label: string;
  count: number;
  active: boolean;
  agentic?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'flex items-center gap-2 rounded-sm px-2.5 py-2 text-left text-sm transition-colors duration-micro ease-standard',
        'pointer-coarse:min-h-[44px]',
        active ? 'bg-surface font-semibold text-ink' : 'text-ink-2 hover:bg-surface',
        agentic && !active && 'text-brand-ink',
      )}
    >
      {agentic && <Sparkles className="h-3.5 w-3.5 shrink-0 text-brand" aria-hidden />}
      <span className="min-w-0 flex-1 truncate">{label}</span>
      <span className="shrink-0 tabular-nums text-xs text-ink-3">{count}</span>
    </button>
  );
}

/**
 * One step, as a card.
 *
 * The popover's tiles were captioned icons with no border, deliberately: they
 * sat four-across in a 664px panel where a box around a ragged two-line name
 * read as a broken card. At 880px with a description under the name there is a
 * real card to draw, and the description is what makes the catalogue choosable
 * without hovering every entry to find out what it does.
 */
function StepCard({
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
      disabled={disabled}
      title={disabledReason ?? manifest.description}
      onClick={onPick}
      onMouseEnter={onHover}
      onFocus={onHover}
      className={cn(
        'flex items-start gap-2.5 rounded-md border border-transparent p-2 text-left transition-colors duration-micro ease-standard',
        'pointer-coarse:min-h-[44px]',
        disabled
          ? 'cursor-not-allowed opacity-45'
          : cn('cursor-pointer hover:bg-surface-2', active && 'border-brand bg-brand-soft'),
      )}
    >
      <span
        aria-hidden
        className="relative flex size-9 shrink-0 items-center justify-center rounded-md"
        /* Same derivation as the canvas tile and the palette row: pick a step
           here and its colour does not change on the way to the canvas. */
        style={tileStyle(tile)}
      >
        <NodeIcon type={manifest.name} manifest={manifest} size={22} />
        {isAgentic(manifest.name) && (
          <span className="absolute -right-1 -top-1 text-xs leading-none text-brand">✦</span>
        )}
      </span>
      <span className="min-w-0 flex-1">
        <span
          className={cn(
            'block truncate text-sm font-semibold',
            active && !disabled ? 'text-brand-ink' : 'text-ink',
          )}
        >
          {manifest.display_name}
        </span>
        <span className="line-clamp-2 block text-xs leading-[1.35] text-ink-3">
          {disabledReason ?? manifest.description}
        </span>
      </span>
    </button>
  );
}
