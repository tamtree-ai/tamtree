/**
 * ViewToggle — a segmented Cards/Table (or similar) switch for a listing
 * toolbar's `trailing` slot (task 6.1, L4). `role="radiogroup"` +
 * `aria-checked`, not a plain button row — it's a choice of one, not a set of
 * independent actions.
 */

import type { LucideIcon } from 'lucide-react';

import { cn } from '../../lib/utils';

export interface ViewToggleOption<T extends string> {
  value: T;
  label: string;
  icon: LucideIcon;
}

export interface ViewToggleProps<T extends string> {
  value: T;
  onChange: (value: T) => void;
  options: ViewToggleOption<T>[];
  'aria-label'?: string;
  className?: string;
}

export function ViewToggle<T extends string>({
  value,
  onChange,
  options,
  'aria-label': ariaLabel = 'View',
  className,
}: ViewToggleProps<T>) {
  return (
    <div
      role="radiogroup"
      aria-label={ariaLabel}
      className={cn(
        'inline-flex overflow-hidden rounded-[10px] border border-hairline',
        className,
      )}
    >
      {options.map((option) => {
        const Icon = option.icon;
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={option.label}
            onClick={() => onChange(option.value)}
            className={cn(
              'grid h-[30px] w-[34px] place-items-center transition-colors',
              active ? 'bg-brand-soft text-brand-ink' : 'text-ink-3 hover:text-ink-2',
            )}
          >
            <Icon size={15} strokeWidth={2} aria-hidden />
          </button>
        );
      })}
    </div>
  );
}
