import { useCallback, useEffect, useRef, useState } from 'react';
import type { HTMLAttributes, ReactNode, TdHTMLAttributes, ThHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';
import { Button, type ButtonProps } from './button';
import { statusEdge, type EdgeTone } from './status-edge';

/* Meridian's `.table` as composable parts.
 *
 * Seventeen pages hand-rolled this markup with their own padding and their own
 * header size, which is how a "fixed" scale ends up with four header sizes in
 * one product. The parts are deliberately thin — a generic column-config table
 * would fight every listing that needs one bespoke cell, and every listing has
 * one.
 *
 * Status belongs on the row edge, not in a per-row badge (rule 05). The edge
 * is drawn by the row's *first cell*, not by the `<tr>`: a `::before` on a
 * `display: table-row` box is laid out as an anonymous table-cell, which shunts
 * every real cell one column to the right of its header. So `tone` goes on
 * `Td`/`TdTitle`, which are `display: table-cell` and position it correctly.
 */

/**
 * The panel a table sits in — owns the border, radius and horizontal scroll.
 *
 * And now says so. `overflow-x-auto` was correct and completely silent: under
 * macOS overlay scrollbars a table 324px wider than its panel showed no cue at
 * all, and four columns — including the row's actions menu — were unreachable
 * until someone happened to swipe sideways over it. Meridian's `.scroll-x` is
 * only `overflow-x: auto`; the affordance was never drawn.
 *
 * Two cues, because there are two kinds of person here. A fade on whichever
 * edge still has content behind it, which is what a mouse user reads; and
 * `tabIndex={0}` on the scroll container when — and only when — it actually
 * scrolls, which is what makes the hidden columns reachable from the keyboard
 * at all. Adding the tab stop unconditionally would put an empty stop in front
 * of every table in the product, so it tracks the measurement.
 */
export function TableFrame({
  className,
  children,
  label,
}: {
  className?: string;
  children: ReactNode;
  /** Names the scrollable region for screen readers. */
  label?: string;
}) {
  const scroller = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ start: false, end: false });

  const measure = useCallback(() => {
    const el = scroller.current;
    if (!el) return;
    // 1px of slack: sub-pixel layout leaves scrollLeft a hair short of the end
    // on zoomed or fractional-DPI displays, and a fade that never quite goes
    // away is worse than no fade.
    const max = el.scrollWidth - el.clientWidth;
    setEdges({ start: el.scrollLeft > 1, end: max > 1 && el.scrollLeft < max - 1 });
  }, []);

  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    measure();
    el.addEventListener('scroll', measure, { passive: true });
    // Both boxes matter: the panel resizing, and the table inside it changing
    // width when rows filter down to a narrower set.
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    if (el.firstElementChild) observer.observe(el.firstElementChild);
    return () => {
      el.removeEventListener('scroll', measure);
      observer.disconnect();
    };
  }, [measure]);

  const scrollable = edges.start || edges.end;

  return (
    <div className={cn('relative rounded border border-line bg-surface', className)}>
      <div
        ref={scroller}
        className="overflow-x-auto rounded-[inherit]"
        tabIndex={scrollable ? 0 : undefined}
        role={scrollable && label ? 'region' : undefined}
        aria-label={scrollable && label ? label : undefined}
      >
        {children}
      </div>
      {edges.start && <ScrollFade side="start" />}
      {edges.end && <ScrollFade side="end" />}
    </div>
  );
}

/** The edge cue. `--surface` because that is what the fade resolves onto in
 *  both themes; the header row's `--nested` is 28px of the panel's height and
 *  not worth a second gradient. */
function ScrollFade({ side }: { side: 'start' | 'end' }) {
  return (
    <span
      aria-hidden
      className={cn(
        'pointer-events-none absolute inset-y-px w-8 rounded-[inherit]',
        side === 'end'
          ? 'right-px bg-gradient-to-l from-surface to-transparent'
          : 'left-px bg-gradient-to-r from-surface to-transparent',
      )}
    />
  );
}

export function Table({ className, ...props }: HTMLAttributes<HTMLTableElement>) {
  return <table className={cn('w-full border-collapse text-left text-sm', className)} {...props} />;
}

/** Header cell — the micro-label, same as every other label in the system. */
/** `numeric` right-aligns — the honest name, because a number column wants
 *  the alignment *and* the tabular figures, and never one without the other. */
export function Th({
  className,
  numeric,
  ...props
}: ThHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean }) {
  return (
    <th
      className={cn(
        'border-b border-line bg-nested px-4 py-2.5 text-xs font-semibold tracking-[0.06em]',
        'whitespace-nowrap text-ink-3 uppercase',
        numeric ? 'text-right' : 'text-left',
        className,
      )}
      {...props}
    />
  );
}

export function Tr({
  className,
  interactive,
  ...props
}: HTMLAttributes<HTMLTableRowElement> & { interactive?: boolean }) {
  return (
    <tr
      className={cn(
        'transition-colors last:[&>td]:border-b-0',
        interactive && 'cursor-pointer hover:bg-nested',
        className,
      )}
      {...props}
    />
  );
}

export function Td({
  className,
  numeric,
  tone,
  ...props
}: TdHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean; tone?: EdgeTone }) {
  return (
    <td
      className={cn(
        'border-b border-line py-3 align-middle',
        // `tone` also buys the 3px the edge occupies, so the text still starts
        // 16px from the cell's inside face and stays on the header's grid.
        tone ? cn('pr-4 pl-[19px]', statusEdge(tone)) : 'px-4',
        numeric && 'text-right tabular-nums',
        className,
      )}
      {...props}
    />
  );
}

/** The emphasised first cell — the thing the row is about, and where the row's
 *  status edge is drawn. */
export function TdTitle({
  className,
  ...props
}: TdHTMLAttributes<HTMLTableCellElement> & { tone?: EdgeTone }) {
  return <Td className={cn('font-[560] text-ink', className)} {...props} />;
}

/**
 * The actions cell at the end of an interactive row.
 *
 * It exists for one line — `event.stopPropagation()`. Without it, opening the
 * row's overflow menu also fires the `<Tr interactive>`'s `onClick` and
 * navigates away from the row you were trying to act on. Twenty listing pages
 * are about to write this cell; this is the one that already remembers.
 */
export function RowActions({ children }: { children: ReactNode }) {
  return (
    <Td numeric onClick={(event) => event.stopPropagation()}>
      <div className="flex items-center justify-end gap-0.5">{children}</div>
    </Td>
  );
}

/**
 * One action inside a `RowActions` cell, drawn as an icon.
 *
 * Row actions were written as ghost buttons carrying their label in text —
 * "Edit", "Remove", "Test", "Edit & embed" — so the last column was as wide as
 * its longest word, four of them in a row read as a sentence, and Remove sat
 * at the same weight as Edit with nothing but the word to tell them apart. The
 * icon says it in a fixed 28px square, which is also what lets the same cell
 * hold one action or four without the column moving.
 *
 * **`label` is required.** An icon with no accessible name is a button a
 * screen reader announces as "button", and a pointer user has to click to
 * identify. It becomes both the accessible name and the native tooltip, so the
 * word is still there for anyone who wants it — it just isn't taking up a
 * column any more.
 */
export function RowActionButton({
  label,
  icon,
  danger,
  className,
  ...props
}: Omit<ButtonProps, 'variant' | 'size' | 'children' | 'aria-label' | 'title'> & {
  label: string;
  icon: ReactNode;
  /** Destructive tint. The icon alone shouldn't be the only signal — these all
   *  open a `ConfirmDialog` that names what is about to go. */
  danger?: boolean;
}) {
  return (
    <Button
      variant="icon"
      size="sm"
      aria-label={label}
      title={label}
      icon={icon}
      className={cn(danger && 'text-danger-ink hover:bg-danger-soft hover:text-danger-ink', className)}
      {...props}
    />
  );
}

/**
 * A table-shaped loading state, for the listings whose result is a table.
 *
 * Nine pages rendered `<p>Loading…</p>` here — a single grey line where a table
 * is about to be, so the page reflows the moment it arrives and, until then,
 * says nothing about what is coming. `EntityCardSkeleton` already covers the
 * card listings; this is its table half, and lives beside the table it stands
 * in for so the two cannot drift.
 *
 * `aria-hidden`: a screen reader gets the busy state from the live region the
 * page already has, and a grid of empty boxes read aloud is noise.
 */
export function TableSkeleton({
  rows = 5,
  columns = 4,
  className,
}: {
  rows?: number;
  columns?: number;
  className?: string;
}) {
  return (
    <div
      aria-hidden
      className={cn('overflow-hidden rounded border border-line bg-surface', className)}
    >
      <div className="flex gap-4 border-b border-line px-4 py-2.5">
        {Array.from({ length: columns }, (_, column) => (
          <div key={column} className="h-3 flex-1 animate-pulse rounded-sm bg-surface-2" />
        ))}
      </div>
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="flex gap-4 border-b border-line px-4 py-3.5 last:border-b-0">
          {Array.from({ length: columns }, (_, column) => (
            <div
              key={column}
              // The first cell is the one the row is about, so it reads wider —
              // a grid of identical bars looks like a loading spinner, not like
              // the table it is standing in for.
              className={cn(
                'h-3.5 animate-pulse rounded-sm bg-surface-2',
                column === 0 ? 'flex-[1.6]' : 'flex-1',
              )}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
