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
  className?: string;
}

export function FilterButton({
  open,
  onToggle,
  count,
  controls,
  label = 'Filters',
  className,
}: FilterButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      icon={<SlidersHorizontal className="h-4 w-4" aria-hidden />}
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
      className={className}
    >
      {label}
      {count > 0 && (
        <span className="ml-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-brand-soft px-1 text-xs font-semibold text-brand-ink tabular-nums">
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
  className?: string;
}

export function FilterRow({ id, open, onClear, children, className }: FilterRowProps) {
  if (!open) return null;
  return (
    <div
      id={id}
      className={cn(
        'mt-3 flex flex-wrap items-center gap-2 rounded border border-line bg-nested px-3 py-2.5',
        className,
      )}
    >
      <span className="text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">Filter by</span>
      {children}
      {onClear && (
        <Button size="sm" variant="ghost" className="ml-auto" onClick={onClear}>
          Clear filters
        </Button>
      )}
    </div>
  );
}
