import type { HTMLAttributes, ReactNode, TdHTMLAttributes, ThHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';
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

/** The panel a table sits in — owns the border, radius and horizontal scroll. */
export function TableFrame({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn('overflow-x-auto rounded border border-line bg-surface', className)}>
      {children}
    </div>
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
