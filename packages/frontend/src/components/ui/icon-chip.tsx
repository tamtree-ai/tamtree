import type { LucideIcon } from 'lucide-react';

import { cn } from '../../lib/utils';

/**
 * A2: the rounded icon wash every rule/check/log row now uses (mockup
 * `.ico` — brand-soft background, brand ink, never grey). `tone="off"`
 * mirrors the mockup's `.row.off .ico` for a disabled or errored check.
 */
export interface IconChipProps {
  icon: LucideIcon;
  tone?: 'brand' | 'off';
  size?: number;
  className?: string;
}

export function IconChip({ icon: Icon, tone = 'brand', size = 34, className }: IconChipProps) {
  return (
    <span
      aria-hidden
      className={cn(
        'grid shrink-0 place-items-center rounded-[10px]',
        tone === 'off' ? 'bg-critical-soft text-critical-ink' : 'bg-brand-soft text-brand-ink',
        className,
      )}
      style={{ width: size, height: size }}
    >
      <Icon size={Math.round(size * 0.5)} strokeWidth={2} />
    </span>
  );
}
