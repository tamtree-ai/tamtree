/**
 * ViewToggle — a segmented Cards/Table (or similar) switch, for a listing
 * toolbar's `trailing` slot or a `PageActions` cluster (task 6.1, L4).
 * `role="radiogroup"` + `aria-checked`, not a plain button row — it's a choice
 * of one, not a set of independent actions.
 *
 * `withLabels` writes the label beside the icon instead of hiding it in an
 * `aria-label`. Use it wherever the toggle sits in a row of *labelled* buttons —
 * a header action cluster — because two glyphs in a bordered box next to
 * "Filters" and "New record" read as two more icon buttons, and nothing says
 * they are one exclusive choice. In a toolbar of chips the icons alone are
 * enough, so that call site stays as it is.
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
  /** Show each option's label next to its icon. Off by default: the toolbar
   *  call sites are icon-only and stay that way. */
  withLabels?: boolean;
  'aria-label'?: string;
  className?: string;
}

export function ViewToggle<T extends string>({
  value,
  onChange,
  options,
  withLabels = false,
  'aria-label': ariaLabel = 'View',
  className,
}: ViewToggleProps<T>) {
  return (
    <div
      role="radiogroup"
      aria-label={ariaLabel}
      className={cn(
        'inline-flex overflow-hidden border',
        // In a cluster of buttons the group takes the button radius and the
        // 3:1 control border, so it reads as one of them. The icon-only
        // toolbar variant is unchanged.
        withLabels ? 'rounded-btn border-line-2' : 'rounded-md border-line',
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
            // With the label written out, the text *is* the accessible name;
            // an aria-label repeating it would only be a second place to
            // forget to translate.
            aria-label={withLabels ? undefined : option.label}
            onClick={() => onChange(option.value)}
            className={cn(
              'inline-flex items-center justify-center gap-1.5 transition-colors',
              // Matches the 34px button height when it sits among buttons, and
              // keeps the tighter 30px in a toolbar row of 28px chips.
              withLabels ? 'h-[32px] px-2.5 text-sm font-[520]' : 'h-[30px] w-[34px]',
              active ? 'bg-brand-soft text-brand-ink' : 'text-ink-3 hover:text-ink-2',
            )}
          >
            <Icon size={15} strokeWidth={2} aria-hidden />
            {withLabels && option.label}
          </button>
        );
      })}
    </div>
  );
}
