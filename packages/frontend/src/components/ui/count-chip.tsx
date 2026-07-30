/**
 * CountChip — a small "N of something" pill for an `EntityCard`'s `chips` row
 * (task 6.2, L7). Pluralisation is the **caller's** job: `1 tool` / `9 tools`
 * is decided at the call site (the label is passed in whole), never guessed
 * by a heuristic here.
 */

import { cn } from '../../lib/utils';

export interface CountChipProps {
  count: number | string;
  label: string;
  tone?: 'neutral' | 'warning';
}

export function CountChip({ count, label, tone = 'neutral' }: CountChipProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11.5px] font-medium',
        tone === 'neutral'
          ? 'border border-hairline bg-nested text-ink-2'
          : 'bg-warning-soft text-warning-ink',
      )}
    >
      <span className={cn('tabular-nums', tone === 'neutral' && 'font-semibold text-ink')}>
        {count}
      </span>{' '}
      {label}
    </span>
  );
}
