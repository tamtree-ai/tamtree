/**
 * FilterButton + FilterRow — the listing toolbar's filter disclosure.
 *
 * The sample listing hand-rolled both, and said so in place: "the count badge
 * on the button is the one thing the benchmark hand-rolls. When a second
 * consumer appears it becomes a primitive — IA9 — rather than a second copy."
 * Twenty listing pages are that second consumer.
 *
 * Two things are load-bearing and are the reason this is a component rather
 * than a snippet to copy:
 *
 * 1. **The count.** A hidden active filter otherwise looks like an empty
 *    result. Count only what the revealed row holds — the search box and the
 *    tabs are already on screen, and putting a number on the button for
 *    something the user can see is noise.
 * 2. **The `aria-expanded` / `aria-controls` pairing.** `FilterRow` takes
 *    `open` and renders `null` itself rather than leaving a `{open && …}` at
 *    the call site, so the id that wires the two together cannot be written in
 *    one place and forgotten in the other.
 */

import { SlidersHorizontal } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';
import { Button } from './button';

export interface FilterButtonProps {
  /** Whether the row it controls is revealed. */
  open: boolean;
  onToggle: () => void;
  /**
   * How many filters in the revealed row are active. `0` renders no badge.
   * Do **not** count the search box or the tabs — they are already visible.
   */
  count: number;
  /** The `id` of the `FilterRow` this reveals. Must match that row's `id`. */
  controls: string;
  label?: string;
  /** The run drawer's scale — see `Table`'s density note. A 28px toolbar button
   *  over a 26px table row is the tell that the toolbar came from a page. */
  dense?: boolean;
  className?: string;
}

export function FilterButton({
  open,
  onToggle,
  count,
  controls,
  label = 'Filters',
  dense,
  className,
}: FilterButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      icon={
        <SlidersHorizontal className={dense ? 'h-3.5 w-3.5' : 'h-4 w-4'} aria-hidden />
      }
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
      className={cn(dense && 'h-[22px] gap-1 px-2 text-xs font-bold', className)}
    >
      {label}
      {count > 0 && (
        <span
          className={cn(
            'ml-0.5 grid place-items-center rounded-full bg-brand-soft font-semibold text-brand-ink tabular-nums',
            dense ? 'h-4 min-w-4 px-1 text-[10px]' : 'h-[18px] min-w-[18px] px-1 text-xs',
          )}
        >
          {count}
        </span>
      )}
    </Button>
  );
}

export interface FilterRowProps {
  /** Must equal the `controls` of the `FilterButton` that reveals this row. */
  id: string;
  open: boolean;
  /** Renders `Clear filters` at `ml-auto` when given. Omit when nothing is active. */
  onClear?: () => void;
  /** The `FilterChip`s. At most two dimensions — a third means the tabs are
   *  doing the wrong job. */
  children: ReactNode;
  /** Match the `FilterButton` that reveals this row. */
  dense?: boolean;
  className?: string;
}

export function FilterRow({ id, open, onClear, children, dense, className }: FilterRowProps) {
  if (!open) return null;
  return (
    <div
      id={id}
      className={cn(
        'mt-3 flex flex-wrap items-center rounded border border-line bg-nested',
        dense ? 'gap-1.5 px-2.5 py-1.5' : 'gap-2 px-3 py-2.5',
        className,
      )}
    >
      <span
        className={cn(
          'text-xs text-ink-3 uppercase',
          dense ? 'font-bold tracking-[0.05em]' : 'font-semibold tracking-[0.06em]',
        )}
      >
        Filter by
      </span>
      {children}
      {onClear && (
        <Button
          size="sm"
          variant="ghost"
          className={cn('ml-auto', dense && 'h-[22px] px-2 text-xs font-bold')}
          onClick={onClear}
        >
          Clear filters
        </Button>
      )}
    </div>
  );
}
