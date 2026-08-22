/**
 * A3 — the run, drawn as the tree it actually is. Written for the drawer,
 * shared with `/runs/:id` since V1.
 *
 * The flat step list this replaces did not so much hide a run's nesting as lie
 * about it: a sub-flow's twelve steps sat inline between the step that invoked
 * them and the one after, and a loop's four hundred passes read as four hundred
 * siblings of the parent flow. Indentation is the fix, and everything else here
 * follows from making indentation readable at 366px.
 *
 * Row anatomy, left to right:
 * `[twisty] [status] [name / description] [SUB-FLOW|LOOP] [n items] … [duration]`
 *
 * - **The name is the workflow's word for the step, not its id** (§4.3), and
 *   only where a caller could say so — see `nodeName` and `describe`. The id is
 *   not thrown away; it moves to the row's `title`.
 * - **The description is a second line, and opt-in** (`subtitles`): see the
 *   prop's own note for why the drawer does not take it.
 * - **The twisty is hidden, not absent, on a leaf.** Labels that shift left by
 *   14px depending on whether a step happened to have children make the tree
 *   impossible to scan down.
 * - **No step-type text.** The type is already on the canvas tile and in the
 *   panel header; a third printing is what makes a narrow tree read as clutter.
 * - **The item count appears only on success** (`run-detail.ts`) — a running
 *   row's count is half a number about to change.
 * - **Status is a shape and a colour, and a word wherever there is room**
 *   (WCAG 1.4.1): the dot carries a glyph, and the row's title attribute names
 *   the status for a mouse, and A6's expanded columns print it outright.
 *
 * Keyboard is `role="tree"`'s standard contract — `↑↓` move, `→` expands or
 * descends, `←` collapses or climbs, `Enter`/`Space` selects — with real DOM
 * focus moving between rows, which is what makes the scroller follow along for
 * free. The twisty is a `<span>`, not a `<button>`: a focusable control inside
 * every treeitem doubles the tab stops and gives a screen reader two things per
 * row to announce, and the keyboard already has `→`/`←` for the same job.
 */

import { ChevronDown, Search } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef } from 'react';

import { Input } from '../../ui';
import { cn } from '../../../lib/utils';
import { RUN_STATUS_ICON } from '../RunStatusBadge';
import {
  clockTime,
  durationLabel,
  isWaitingRow,
  itemFlow,
  rowItemLabel,
  skippedReason,
  statusWord,
  type RunOverallStatus,
} from './run-detail';
import { nodeName, type RunNode } from './run-tree';
import type { VisibleRow } from './tree-state';

/** One nesting level, in px. Small on purpose: at 15px a four-deep loop still
 *  fits inside a 366px tree with its label intact, and the guide line does the
 *  work a bigger indent would. */
const INDENT_PX = 15;
/** Where a row's content starts before indenting. */
const GUTTER_PX = 10;
/** Half the twisty, so the guide line runs *through* the parent's twisty rather
 *  than beside it. */
const TWISTY_CENTRE_PX = 7;

export interface RunTreeProps {
  rows: VisibleRow[];
  /** The row the detail pane is answering about. */
  focusedId: string | null;
  onSelect: (node: RunNode) => void;
  onToggle: (node: RunNode) => void;
  onSetExpanded: (node: RunNode, expanded: boolean) => void;
  onShowMore: (node: RunNode) => void;
  errorsOnly: boolean;
  onErrorsOnlyChange: (value: boolean) => void;
  onToggleAll: () => void;
  allCollapsed: boolean;
  /**
   * §4.9 — give the tree a search box.
   *
   * Opt-in for the same reason `subtitles` is, and it is the same caller who
   * says yes: the toolbar is one 26px strip, and a box wide enough to type a
   * step id into leaves the 366px drawer no room for the filter and the
   * collapse control beside it. `/runs/:id` gives the tree 38% of a page column
   * and has the row to spare. The drawer opts in by passing three props if a
   * long run in a dock ever proves the harder case.
   */
  searchable?: boolean;
  /** What is in that box. Owned by the caller, because the rows it filters are
   *  built there — see `useRunTree`. */
  query?: string;
  onQueryChange?: (value: string) => void;
  runFinished: boolean;
  /** D4: the step an approval gate has this run parked on. Its row says it is
   *  waiting rather than running, which is what the engine's own row cannot. */
  waitingStepId?: string | null;
  /**
   * The run's own status, for the **root row only**. The tree rolls a group's
   * status up from its children, which is the right answer for a sub-flow and
   * the wrong one for the run: no row is ever `awaiting_human` and none is ever
   * `cancelled`, so a rollup calls a parked run *running* and a stopped one
   * *done*. Seen in a browser with the pane's header saying "Waiting for you"
   * two inches from a root row saying "Running".
   */
  runStatus?: RunOverallStatus;
  /** Expanded mode prints the status, counts and start time as columns (A6).
   *  Docked shows only what fits. */
  wide?: boolean;
  /**
   * §4.3: give every row a second line — its one-line description, or its
   * status where it has none.
   *
   * A prop rather than "print it whenever there is one", for two reasons. Rows
   * that mix one-line and two-line heights inside one tree read as a list that
   * has lost its rhythm, and only the caller knows whether the width is there:
   * the drawer's tree is 366px beside a canvas already naming every node, and
   * `/runs/:id` gives it 38% of a page column and has no canvas at all.
   */
  subtitles?: boolean;
}

/**
 * `scrollIntoView({ block: 'nearest' })`, scoped to one scroller.
 *
 * The native call is right about *what* to do and wrong about *where*: it
 * scrolls every scrollable ancestor, so a tree living in a page scrolls the
 * page. This does the same arithmetic against a single element and touches
 * nothing above it.
 */
function revealWithin(scroller: HTMLElement | null, row: HTMLElement | null | undefined): void {
  if (!scroller || !row) return;
  const view = scroller.getBoundingClientRect();
  const box = row.getBoundingClientRect();
  if (box.top < view.top) scroller.scrollTop -= view.top - box.top;
  else if (box.bottom > view.bottom) scroller.scrollTop += box.bottom - view.bottom;
}

export function RunTree({
  rows,
  focusedId,
  onSelect,
  onToggle,
  onSetExpanded,
  onShowMore,
  errorsOnly,
  onErrorsOnlyChange,
  onToggleAll,
  allCollapsed,
  searchable = false,
  query = '',
  onQueryChange,
  runFinished,
  waitingStepId = null,
  runStatus,
  wide = false,
  subtitles = false,
}: RunTreeProps) {
  const scroller = useRef<HTMLDivElement>(null);

  /*
   * Which row carries the tree's single tab stop.
   *
   * Normally the focused one — but a filter can hide it, and **search hides it
   * almost every time**: the first keystroke narrows the tree to rows that are
   * usually not the row the pane is answering about. With `tabIndex` keyed on
   * focus alone, every row was then `-1` and the tree fell out of the tab order
   * entirely, leaving a keyboard reader with a search box and no way into the
   * results. The first drawn row takes the stop instead — the same fallback a
   * roving-tabindex widget makes when nothing is selected yet.
   */
  const tabStop = useMemo(() => {
    const index = rows.findIndex((row) => row.kind === 'node' && row.node.id === focusedId);
    return index === -1 ? 0 : index;
  }, [rows, focusedId]);

  /* The focused row is scrolled back into view when it changes from *outside*
     the tree — a canvas click, or auto-expand landing on a failure six rows
     below the fold. Selecting a row with the keyboard focuses the element,
     which the browser scrolls to on its own; this covers the case where nothing
     was focused here at all. */
  useEffect(() => {
    if (!focusedId) return;
    const row = scroller.current?.querySelector<HTMLElement>(`[data-row-id="${cssEscape(focusedId)}"]`);
    revealWithin(scroller.current, row);
  }, [focusedId, rows]);

  const move = useCallback((index: number, delta: number) => {
    const target = scroller.current?.querySelectorAll<HTMLElement>('[data-row-id]')[index + delta];
    /* `preventScroll`, then scroll the tree ourselves. Both halves matter on a
       page: focusing an element and `scrollIntoView` each walk *every*
       scrollable ancestor, and on `/runs/:id` the outermost one is the document.
       Picking a step would scroll the page out from under the reader — which is
       the one thing the split workspace exists to stop (V2). In the drawer this
       was invisible, because nothing behind a fixed panel scrolls. */
    target?.focus({ preventScroll: true });
    revealWithin(scroller.current, target ?? null);
  }, []);

  const onKeyDown = useCallback(
    (event: React.KeyboardEvent, row: VisibleRow, index: number) => {
      switch (event.key) {
        case 'ArrowDown':
          event.preventDefault();
          move(index, 1);
          return;
        case 'ArrowUp':
          event.preventDefault();
          move(index, -1);
          return;
        case 'ArrowRight':
          event.preventDefault();
          if (row.kind !== 'node') return;
          // Open a closed group; on an already-open one, descend to its first
          // child — the same two-step `→` every file tree has.
          if (row.expandable && !row.expanded) onSetExpanded(row.node, true);
          else if (row.expandable) move(index, 1);
          return;
        case 'ArrowLeft':
          event.preventDefault();
          if (row.kind !== 'node') return;
          if (row.expandable && row.expanded) onSetExpanded(row.node, false);
          else move(index, -1); // climb: the parent is the row above at this depth
          return;
        case 'Enter':
        case ' ':
          event.preventDefault();
          if (row.kind === 'more') onShowMore(row.parent);
          else onSelect(row.node);
          return;
        default:
      }
    },
    [move, onSelect, onSetExpanded, onShowMore],
  );

  return (
    <div className="flex min-h-0 min-w-0 flex-col">
      {searchable && (
        /* Its own row, above the filters rather than beside them. A search box
           sharing a 26px strip with two buttons is a search box you cannot read
           what you typed into — and this is the control a forty-step run is
           navigated with, so it gets the width. */
        <div className="shrink-0 border-b border-line px-2.5 py-1.5">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3"
              aria-hidden
            />
            <Input
              type="search"
              value={query}
              onChange={(event) => onQueryChange?.(event.target.value)}
              placeholder="Find a step…"
              aria-label="Find a step"
              className="h-7 py-0 pl-7 text-sm"
            />
          </div>
        </div>
      )}
      {/* §4.9: the filters, and **no caption**. This bar used to open with
          `EXECUTION TREE` in small caps — a label for a panel that is already
          under a heading saying `Step by step`, in a column whose first row now
          says `The whole run`. The prototype's left column starts at the search
          box, and so does this: the strip is a toolbar, not a title. */}
      <div className="flex shrink-0 items-center gap-1 border-b border-line px-2.5 py-1">
        <div className="ml-auto flex items-center gap-0.5">
          {/* In the toolbar, not behind an overflow menu: on a failed run this
              is the first thing anyone reaches for, and a filter you have to
              find is a filter nobody uses.

              **Problems only**, not *Errors only* (§4.9). The same plain
              vocabulary D-V1 settled for the status words: this filter keeps
              every branch a *reader* would call a problem, and "error" is the
              engine's word for it. Renamed on both surfaces at once, because a
              filter called one thing in the drawer and another on the page is
              the split D-V1 exists to end. */}
          <button
            type="button"
            aria-pressed={errorsOnly}
            onClick={() => onErrorsOnlyChange(!errorsOnly)}
            className={cn(
              'rounded-btn px-2 py-0.5 text-xs font-bold',
              errorsOnly
                ? 'bg-danger-soft text-danger-ink'
                : 'text-ink-3 hover:bg-surface-2 hover:text-ink-2',
            )}
          >
            Problems only
          </button>
          <button
            type="button"
            onClick={onToggleAll}
            className="rounded-btn px-2 py-0.5 text-xs font-bold text-ink-3 hover:bg-surface-2 hover:text-ink-2"
          >
            {allCollapsed ? 'Expand all' : 'Collapse all'}
          </button>
        </div>
      </div>

      {wide && (
        <div className="flex h-[26px] shrink-0 items-center border-b border-line bg-nested pr-3 pl-2.5 text-xs font-bold tracking-[0.05em] text-ink-3 uppercase">
          <span className="flex-1">Step</span>
          <span className="w-[88px]">Status</span>
          <span className="w-[104px]">Items in → out</span>
          <span className="w-[74px]">Duration</span>
          {/* A6's fourth column, and the one the other three cannot answer:
              *when*. Duration says a step took 4s; only a start time says
              which 4s — which is how a run gets lined up against a log, an
              incident, or the step that was supposedly running beside it. */}
          <span className="w-[92px]">Started</span>
        </div>
      )}

      <div
        ref={scroller}
        role="tree"
        aria-label="Execution tree"
        className="min-h-0 flex-1 overflow-auto py-1"
      >
        {/*
          * **One row is the empty state here, not zero rows.** `visibleRows`
          * always draws the run root — a filter that can blank the tree
          * entirely reads as a broken tree — so `rows.length === 0` happens
          * only where there is no tree at all. Testing for it was the whole
          * condition until a browser showed what that means: turn on
          * *Problems only* over a run that failed nowhere and the five steps
          * vanish under a root row, with nothing on screen saying why. Both
          * sentences below were unreachable code.
          */}
        {rows.length <= 1 && (
          <p className="px-3 py-2 text-sm text-ink-3">
            {query.trim()
              ? `No step matches “${query.trim()}”.`
              : errorsOnly
                ? 'Nothing failed in this run.'
                : 'No steps have been recorded yet.'}
          </p>
        )}
        {rows.map((row, index) =>
          row.kind === 'more' ? (
            <div
              key={row.id}
              data-row-id={row.id}
              role="treeitem"
              aria-level={row.level + 1}
              aria-label={`Show more — ${row.shown} of ${row.total} shown`}
              tabIndex={index === tabStop ? 0 : -1}
              onClick={() => onShowMore(row.parent)}
              onKeyDown={(event) => onKeyDown(event, row, index)}
              style={{ paddingLeft: GUTTER_PX + row.level * INDENT_PX }}
              className="flex h-[26px] cursor-pointer items-center gap-1.5 pr-3 text-xs text-ink-3 hover:bg-nested focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus"
            >
              <span className="font-semibold text-brand-ink">Show more</span>
              <span className="tabular-nums">
                — showing {row.shown.toLocaleString()} of {row.total.toLocaleString()}
              </span>
            </div>
          ) : (
            <TreeRow
              key={row.id}
              row={row}
              index={index}
              focused={row.node.id === focusedId}
              tabStop={index === tabStop}
              runFinished={runFinished}
              waitingStepId={waitingStepId}
              runStatus={runStatus}
              wide={wide}
              subtitles={subtitles}
              onSelect={onSelect}
              onToggle={onToggle}
              onKeyDown={onKeyDown}
            />
          ),
        )}
      </div>
    </div>
  );
}

interface TreeRowProps {
  row: Extract<VisibleRow, { kind: 'node' }>;
  index: number;
  focused: boolean;
  /** This row holds the tree's one tab stop — see `tabStop` above. Separate
   *  from `focused`, because a filter can hide the focused row. */
  tabStop: boolean;
  runFinished: boolean;
  waitingStepId: string | null;
  runStatus?: RunOverallStatus;
  wide: boolean;
  subtitles: boolean;
  onSelect: (node: RunNode) => void;
  onToggle: (node: RunNode) => void;
  onKeyDown: (event: React.KeyboardEvent, row: VisibleRow, index: number) => void;
}

function TreeRow({
  row,
  index,
  focused,
  tabStop,
  runFinished,
  waitingStepId,
  runStatus,
  wide,
  subtitles,
  onSelect,
  onToggle,
  onKeyDown,
}: TreeRowProps) {
  const { node, level, expandable, expanded } = row;
  const name = nodeName(node);
  const items = rowItemLabel(node);
  const waiting = Boolean(
    isWaitingRow(node, waitingStepId),
  );
  /* What this row's state *is*, before it is put into words: its own, except
     for the run root, which takes the run's — see `runStatus`. */
  const state: RunOverallStatus = node.kind === 'run' && runStatus ? runStatus : node.status;
  const status = waiting ? statusWord('awaiting_human', runFinished) : statusWord(state, runFinished);

  return (
    <div
      data-row-id={node.id}
      data-status={state}
      role="treeitem"
      aria-level={level + 1}
      aria-expanded={expandable ? expanded : undefined}
      aria-selected={focused}
      /* Roving tabindex: one tab stop for the whole tree, and the arrows move
         inside it. A tree where every row is a tab stop is a tree nobody tabs
         past. */
      tabIndex={tabStop ? 0 : -1}
      /* The technical id rides along rather than being replaced by the human
         name (§4.3): it is what a person greps a log for, and once the row
         prints `Fetch orders` the tree is the only place it was. */
      title={name === node.label ? `${name} — ${status}` : `${name} (${node.label}) — ${status}`}
      /* Focusing a row is the browser's job on click, and the browser does it by
         scrolling every ancestor until the row is in view — including the page,
         on `/runs/:id`. Taking the focus ourselves is the only way to ask for it
         without the scrolling, and it is the same reason `move()` above focuses
         with `preventScroll`. Belt and braces rather than a fix for an observed
         break: the page holds its offset without this too, because the fixed
         panel height keeps every row inside the tree's own scroller. */
      onMouseDown={(event) => event.preventDefault()}
      onClick={(event) => {
        event.currentTarget.focus({ preventScroll: true });
        onSelect(node);
      }}
      onKeyDown={(event) => onKeyDown(event, row, index)}
      style={{ paddingLeft: GUTTER_PX + level * INDENT_PX }}
      className={cn(
        'relative flex cursor-pointer items-center gap-[9px] pr-3 text-xs',
        /* The subtitled row is the page's, and it takes the design's own
           measure: `.srow` is a 24px mark beside a 14px name over an 11px
           second line, on a row divided from the next. It had been drawing the
           drawer's 11px name at the drawer's row height in a column with 38% of
           a page to spend — a tree that read as a dense sidebar list dropped
           into a full-width panel. `wide` and the bare docked row are
           unchanged: those *are* sidebar lists. */
        wide ? 'h-[30px] text-sm' : subtitles ? 'h-[46px] border-b border-line' : 'h-[26px]',
        'hover:bg-nested focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus',
        /* The selected row is a tinted band with a bar down its inside edge,
           and the tint is the design's: `.srow[aria-selected=true]` is
           `background:var(--brand-soft)` over `border-left:3px solid var(--brand)`.
           
           This row had been focus-blue, on the argument that brand orange means
           *running* on an editor tile and must not also mean *chosen* in the
           tree beside it. The owner overruled it (2026-08-23): brand is the
           product's selection colour everywhere else a row is picked, and a
           tree that alone says *chosen* in blue is the more confusing of the
           two collisions. Nothing else changed — the bar is 3px because the
           design draws 3, and it is still an inset shadow rather than a border
           so the row's height does not move when it is picked. */
        focused && 'bg-brand-soft shadow-[inset_3px_0_0_var(--brand)]',
      )}
    >
      {level > 0 && (
        /* The guide line runs through the *parent's* twisty column, which is
           what visually attaches a child to the row that owns it rather than
           leaving a stack of rows floating at an indent. */
        <span
          aria-hidden
          className="absolute top-0 bottom-0 w-px bg-line"
          style={{ left: GUTTER_PX + (level - 1) * INDENT_PX + TWISTY_CENTRE_PX }}
        />
      )}
      <span
        aria-hidden
        data-twisty
        onClick={(event) => {
          event.stopPropagation();
          onToggle(node);
        }}
        className={cn(
          'grid h-3.5 w-3.5 shrink-0 place-items-center text-line-strong',
          expandable ? 'hover:text-ink-2' : 'invisible',
        )}
      >
        <ChevronDown
          className={cn('h-3 w-3 transition-transform', expandable && !expanded && '-rotate-90')}
        />
      </span>

      <StatusDot status={waiting ? 'awaiting_human' : state} large={subtitles && !wide} />

      <span className={cn('flex min-w-0 flex-col justify-center', wide && 'flex-1')}>
        <span
          className={cn(
            'truncate',
            /* `text-base` only where there is a second line under it — the
               design's `.sr-name`. On a one-line row the name *is* the row and
               takes the row's own size. */
            subtitles && !wide && 'text-base leading-snug',
            /* **Bold is the selection, not the default.** The design says it in
               one line — `.sr-name` takes the body weight and
               `.srow[aria-selected=true] .sr-name{font-weight:700}` — and a
               tree drawn bold throughout has spent its only emphasis before
               anything is picked: forty rows all shouting, and the chosen one
               indistinguishable except by the tint behind it. The run root
               keeps a step up on its children because it is the group they all
               hang from, not a peer of theirs. */
            focused ? 'font-bold text-ink' : node.kind === 'run' ? 'font-semibold text-ink' : 'text-ink',
            /* A row that did not run recedes — the one exception, and it is
               about *colour*, not weight: it says "nothing happened here", not
               "this is less important than the row above it". */
            (node.status === 'idle' || node.status === 'skipped') && 'text-ink-3',
          )}
        >
          {name}
        </span>
        {/* The status where there is no description, which is not a filler: a
            row whose second line is blank on some steps and prose on others is
            a ragged tree, and *what this row is doing* is the one thing always
            worth saying in that space. The prototype does the same. */}
        {subtitles && (
          <span className="truncate text-xs leading-tight text-ink-3">
            {/* A row that never ran has no description and no duration, so
                `|| status` printed its status twice — once here and once in the
                column beside it. What it has instead is a reason, which is the
                only thing about such a row worth a second line. Capitalised
                because this one starts a line; the pane's sentence uses the
                same clause mid-sentence. */}
            {node.description ||
              (node.kind === 'never-ran'
                ? upperFirst(skippedReason(node))
                : status)}
          </span>
        )}
      </span>

      {node.kind === 'subrun' && <KindBadge tone="subrun">SUB-FLOW</KindBadge>}
      {node.kind === 'loop' && <KindBadge tone="loop">LOOP</KindBadge>}

      {!wide && !subtitles && items && (
        <span className="shrink-0 text-xs text-ink-3">{items}</span>
      )}

      {wide && (
        <>
          <span
            className={cn(
              'w-[88px] shrink-0 text-xs font-bold',
              STATUS_TEXT[state] ?? 'text-ink-3',
            )}
          >
            {status}
          </span>
          <span className="w-[104px] shrink-0 text-xs text-ink-3 tabular-nums">
            {itemFlow(node)}
          </span>
        </>
      )}

      {/* Two lines on a two-line row (`.sr-num`): what came out over how long
          it took, right-aligned. Side by side they read as one run-on figure —
          `1 item 5ms` — and the row above already gave the name two lines to
          be read against. The one-line rows keep them inline, because there is
          only the one line. */}
      {subtitles && !wide ? (
        <span className="ml-auto flex shrink-0 flex-col items-end text-xs leading-tight tabular-nums">
          {items && <span className="font-semibold text-ink-2">{items}</span>}
          <span className="text-ink-3">{durationLabel(node, runFinished, waitingStepId)}</span>
        </span>
      ) : (
        <span
          className={cn(
            'shrink-0 text-xs text-ink-3 tabular-nums',
            wide ? 'w-[74px]' : 'ml-auto',
          )}
        >
          {durationLabel(node, runFinished, waitingStepId)}
        </span>
      )}

      {wide && (
        <span className="w-[92px] shrink-0 text-xs text-ink-3 tabular-nums">
          {/* Seconds, no milliseconds — the detail pane's transcript is where
              sub-second ordering is read, and three fractional digits down a
              column of forty rows is noise you have to look past to find the
              minute you came for. A group with no row of its own has no start
              time to print, and prints nothing rather than borrowing one. */}
          {node.startedAt ? clockTime(node.startedAt).slice(0, 8) : '—'}
        </span>
      )}
    </div>
  );
}

/** `gate sent nothing this way` → `Gate sent nothing this way`. Only the first
 *  character, so a name that is already capitalised is left alone. */
function upperFirst(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const STATUS_TEXT: Partial<Record<RunOverallStatus, string>> = {
  succeeded: 'text-good-ink',
  failed: 'text-danger-ink',
  running: 'text-running-ink',
  awaiting_human: 'text-warn-ink',
};

/**
 * The row's status mark. A glyph inside the dot, not colour alone: `succeeded`
 * and `failed` at 14px are two circles that differ only in hue, which is
 * exactly the case 1.4.1 exists for.
 *
 * §4.4: the glyph comes from `RUN_STATUS_ICON`, the same map the badge draws
 * from — a run marked with a check on the page and an alert in the tree would
 * be worse than either. `running` and `idle` keep hand-drawn *shapes* rather
 * than glyphs, and that is not a fork: a pulsing ring and a dashed outline say
 * "in progress" and "nothing here yet" at 14px in a way no 10px icon does.
 *
 * **Two fills, and it is the same rule the tile badge follows**
 * (`tile-status-badge.tsx`, and the design's own words at `.sr-ico`): *success
 * is the expected outcome — it is marked, not shouted*, so `succeeded` and
 * `skipped` are a wash with their own ink on top, and the three states that
 * need a person keep the solid disc. Down a column of forty rows that is what
 * lets the one failure be found without reading any of them.
 *
 * `large` is the page's row (`.sr-ico` is 22px there against the drawer's 14),
 * and it is a size only — the vocabulary is one.
 */
function StatusDot({ status, large = false }: { status: RunOverallStatus; large?: boolean }) {
  const box = large ? 'h-[22px] w-[22px]' : 'h-3.5 w-3.5';
  if (status === 'running') {
    return (
      <span
        aria-hidden
        className={cn(
          'shrink-0 animate-pulse rounded-full border-2 border-running bg-running-soft',
          box,
        )}
      />
    );
  }
  if (status === 'idle') {
    return (
      <span
        aria-hidden
        className={cn('shrink-0 rounded-full border-[1.5px] border-dashed border-line-2', box)}
      />
    );
  }
  const tone =
    status === 'succeeded'
      ? 'bg-good-soft text-good-ink [box-shadow:inset_0_0_0_1px_color-mix(in_srgb,var(--good)_32%,transparent)]'
      : status === 'failed'
        ? 'bg-danger text-white'
        : // A gate is the one non-terminal state a reader is meant to act on,
          // and grey is what every other "nothing to do here" state is.
          status === 'awaiting_human'
          ? 'bg-warn text-white'
          : 'bg-surface-2 text-ink-3 [box-shadow:inset_0_0_0_1px_var(--line-2)]';
  const Glyph = RUN_STATUS_ICON[status] ?? RUN_STATUS_ICON.skipped;
  return (
    <span aria-hidden className={cn('grid shrink-0 place-items-center rounded-full', box, tone)}>
      <Glyph className={large ? 'h-3.5 w-3.5' : 'h-2.5 w-2.5'} strokeWidth={3} />
    </span>
  );
}

function KindBadge({ tone, children }: { tone: 'subrun' | 'loop'; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        'shrink-0 rounded-full px-1.5 py-px text-xs font-extrabold tracking-[0.02em]',
        tone === 'subrun' ? 'bg-brand-soft text-brand-ink' : 'bg-warn-soft text-warn-ink',
      )}
    >
      {children}
    </span>
  );
}

/** `CSS.escape` where it exists (jsdom has it; older Safari does not), falling
 *  back to escaping the characters a run path can actually contain — `.` and
 *  `:`, both of which are selector syntax. */
function cssEscape(value: string): string {
  if (typeof CSS !== 'undefined' && typeof CSS.escape === 'function') return CSS.escape(value);
  return value.replace(/([.:])/g, '\\$1');
}
